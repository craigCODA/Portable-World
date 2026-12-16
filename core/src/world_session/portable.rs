//! The PC trial passes native key events into the existing protected world.
//! Its single validated frame lasts until the session ends.

use super::{
    FRAME_LEN, INVOCATION_LEN, KernelAddressSpace, KernelAddressSpaceBuildOptions, PhysicalMemory,
    ProofWorker, PythBootInfo, ServiceId,
};
use crate::{
    architecture::x86_64::timer,
    input_drivers::PhysicalKeyboardDecoder,
    memory::r#virtual::PhysicalDeviceMapping,
    ps2, serial, session_input,
    usb_boot_keyboard::BootKeyboard,
    usb_keyboard::{UsbKeyboard, UsbLocation},
    usb_xhci_driver::XHCI_DRIVER_MMIO_LEN,
    usb_xhci_probe::{self, MAX_USB_PROBE_CONTROLLERS, UsbController, UsbControllerKind},
};

pub(super) enum Input<'a> {
    Controller(PhysicalKeyboardDecoder),
    Usb(&'a mut UsbKeyboard),
}

impl Input<'_> {
    pub(super) fn poll(&mut self) -> Result<(), &'static str> {
        let decoder = match self {
            Self::Usb(keyboard) => return keyboard.poll(),
            Self::Controller(decoder) => decoder,
        };
        for _ in 0..32 {
            let Some(byte) = ps2::poll_raw_output_byte() else {
                break;
            };
            if let Some(event) = decoder.feed_raw_byte(byte) {
                session_input::publish(event);
            }
        }
        Ok(())
    }
}

// The existing xHCI driver uses a single fixed register window and one set
// of DMA buffers. Build the candidate roots while the bootstrap map is
// available, and activate at most one controller at any time.
pub(super) struct Candidate {
    controller: UsbController,
    mapping: PhysicalDeviceMapping,
    kernel: KernelAddressSpace,
}

type Candidates = [Option<Candidate>; MAX_USB_PROBE_CONTROLLERS];

pub(super) fn prepare(
    boot: &PythBootInfo,
    memory: &mut PhysicalMemory,
) -> Result<Candidates, &'static str> {
    let mut entries = [const { None }; MAX_USB_PROBE_CONTROLLERS];
    let report = usb_xhci_probe::run_probe();
    for (i, entry) in entries.iter_mut().enumerate().take(report.count()) {
        let Some(controller) = report.controller_at(i) else {
            continue;
        };
        if controller.kind != UsbControllerKind::Xhci || controller.command_status & 2 == 0 {
            continue;
        }
        let Ok(mapping) =
            usb_xhci_probe::controller_mmio_mapping_with_len(controller, XHCI_DRIVER_MMIO_LEN)
        else {
            continue;
        };
        let options = KernelAddressSpaceBuildOptions {
            xhci_mmio: Some(mapping),
            ..KernelAddressSpaceBuildOptions::new()
        };
        let kernel =
            KernelAddressSpace::build(memory, boot, options).map_err(|_| "USB_KERNEL_ROOT")?;
        *entry = Some(Candidate {
            controller,
            mapping,
            kernel,
        });
    }
    Ok(entries)
}

fn activate(kernel: &KernelAddressSpace, boot: &PythBootInfo) -> Result<(), &'static str> {
    // SAFETY: every candidate and the fallback root was built above or by
    // run_session for this boot. All map the active aligned kernel stack,
    // code, IDT, page tables and framebuffer for their whole boot lifetime.
    // The only CPU has IF clear, no outstanding worker call or active DMA.
    // Switching an unprepared root here would fault on the next access.
    unsafe { kernel.activate() };
    kernel.validate_active(boot).map_err(|_| "KERNEL_MAPPING")
}

pub(super) fn enter(
    boot: &PythBootInfo,
    kernel: &KernelAddressSpace,
    holder: ServiceId,
    worker: &ProofWorker<INVOCATION_LEN, FRAME_LEN>,
    candidates: Candidates,
) -> Result<(), &'static str> {
    serial::write_line("PYTHOS:WORLD:RAM_ONLY");
    let clock = timer::initialize();
    // SAFETY: on the sole boot CPU the PIC is masked except for the PIT.
    // Restore IF clear after waiting for its first tick, before input startup.
    // CLI has no pointers, alignment or mapped span. Leaving IF set could
    // interrupt the protected exchange on an unsuitable stack.
    unsafe { core::arch::asm!("cli", options(nomem, nostack)) };
    // Both input sources are polled. A PIT tick lets us sleep between
    // polls, but neither source needs an interrupt to deliver an event.
    let can_sleep = clock.is_ok();
    if !can_sleep {
        crate::architecture::x86_64::interrupts::mask_irq(0).map_err(|_| "TIMER_MASK")?;
        serial::write_line("PYTHOS:WORLD:POLL_WITHOUT_TICK");
    }
    let mut last_usb = "No eligible xHCI port";
    for candidate in candidates.into_iter().flatten() {
        activate(&candidate.kernel, boot)?;
        usb_xhci_probe::emit_selected_xhci_identity(candidate.controller);
        let ports = match UsbLocation::attached(candidate.controller, candidate.mapping) {
            Ok(ports) => ports,
            Err(reason) => {
                last_usb = reason;
                serial::write_str("PYTHOS:WORLD:USB_SKIP:");
                serial::write_line(reason);
                continue;
            }
        };
        for usb in ports {
            let mut entered = false;
            let result = usb.with_keyboard(BootKeyboard::new(), |keyboard| {
                entered = true;
                super::run_world(
                    boot,
                    &candidate.kernel,
                    holder,
                    worker,
                    Input::Usb(keyboard),
                    can_sleep,
                )
            });
            // Never rebind the session, or reuse the DMA pages if we could
            // not verify that the previous device can no longer access them.
            if entered || result == Err("USB_PCI_QUIESCE") {
                return result;
            }
            if let Err(reason) = result {
                last_usb = reason;
                serial::write_str("PYTHOS:WORLD:USB_SKIP:");
                serial::write_line(reason);
            }
        }
    }
    activate(kernel, boot)?;
    if let Err(error) = ps2::initialize_keyboard_polling() {
        let ps2 = match error {
            ps2::Ps2Error::KeyboardAckTimeout => "No PS/2 keyboard reply",
            ps2::Ps2Error::ControllerSelfTestFailed => "PS/2 controller test failed",
            _ => "PS/2 controller unavailable",
        };
        serial::write_str("PYTHOS:WORLD:PS2_SKIP:");
        serial::write_line(ps2);
        // Physical testers may have no UART. Keep both observations on
        // the stopped screen, even at the minimum supported resolution.
        crate::framebuffer::render_hardware_probe_lines(
            &boot.framebuffer,
            &[
                "PythOS",
                "No supported keyboard found",
                "Connect a USB keyboard directly",
                "and restart this PC.",
                "",
                ps2,
                "Last USB check",
                last_usb.get(..34).unwrap_or(last_usb),
            ],
        )
        .map_err(|_| "INPUT_DISPLAY")?;
        return Err("NO_KEYBOARD");
    }
    serial::write_line("PYTHOS:WORLD:PS2_POLLING");
    super::run_world(
        boot,
        kernel,
        holder,
        worker,
        Input::Controller(PhysicalKeyboardDecoder::new()),
        can_sleep,
    )
}
