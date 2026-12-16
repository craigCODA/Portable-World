# Portable PC evidence ledger · 16 December 2026 UTC

Local experiment on `experiment/portable-pc` in `repo/pythos/.worktrees/portable-pc`.
The owner asked for a usable experimental build that others can boot during
development. No adoption decision, ABI revision, machine provisioning,
merge, publication or change to the Kai milestone.

## Physical observation · 16 December 2026 UTC

The owner reported a successful Ventoy laptop boot and supplied a recording.
Ventoy 1.1.17 UEFI highlights `pythos-portable-world.iso` at 00:28, then
`Boot in normal mode`. The blank world with the RAM-only notice is visible
by 00:31. The laptop's built-in keyboard is in use as the viewpoint changes.
`PROP 1` appears by 00:47.5 and `SCREEN 2` by 01:07. The view turns away and
returns. Both objects are visible together at 01:33 with revision 2.

Physical boot, keyboard interaction and two edits are demonstrated on this
laptop. The model and keyboard transport remain unidentified. The clip
does not measure drive activity, establish a boot-medium checksum or show
a reboot. The disk traces and restart results below remain QEMU evidence.

The recording, six frames, hashes and timestamps are in the local workspace
under `artifacts/physical-hardware/2026-12-16-portable-world-ventoy/`. Source recording SHA-256
`8a3b2c1dad978f43d32e88dca706d347c70a9b5d251fb3914c83680208fd9ff0`.
The QEMU evidence archive retains the earlier ledger at
`d6f61f2b2efc1f4c7c3b5db20b0399fd3f4095b0`.

## Local QEMU record

- Base and local main at inspection were `97c2957087f4bcfcef5f9696450a3c7fabaa3d8d`.
  The local tracking ref for origin/main matched. No remote refresh or push.
- [Pre-run criteria](acceptance.md) were committed first at
  `e1a59092241ee90dbb17a380d5c0261cc7aa83b9`.
- Tested implementation `8d0d58b844430ff210670098f4795aa466cf9832`.
  [Controls and reproduction](../../../docs/experiments/portable-world.md).
- In the permanent workspace the retained output is in
  `artifacts/qemu/2026-12-16-portable-world/`.
  All run IDs below are under `target/portable-world` unless specified.
  Diagnostic captures are under `target/pc-evidence`. The evidence archive
  includes the logs and raw frame dumps. Disposable disks stay locally under
  the ignored target directory.

## What changed

The retained WD world reached the loader, firmware exit and PythCore without
its configured machine, then stopped in the NVMe check. Its partition,
controller, receiver and port checks belong to a particular storage and input
trial. Leave those checks in place for the image allowed to write. The other
existing world route opens its marked Virtio store. Neither store is required
to interpret the input event, validate an edit, or draw the returned frame.

The opt-in builder uses the existing UEFI ISO, boot handoff, world worker
package, service and task identities, protected exchange, session queue,
frame validator and renderer. It starts with an empty world and retains the
validated frame in RAM. It never opens the store, requests a storage grant
or invokes the native disk drivers. Looking at PCI identity to find an xHCI
controller does not give the worker access to those devices. The build
rejects the persistent NVMe combination. No silent change to a persistent
boot after an identity mismatch.

Automatic input uses the existing PCI walk, fixed mappings, xHCI DMA and
boot HID decoder. Only one candidate root is active. A controller must be
quiesced before DMA memory can be reused. Inspect a supported direct boot
keyboard interface, configure an interrupt IN endpoint, select boot protocol,
or try the existing keyboard-only translated i8042 path and require an ACK.
An unacknowledged controller or a mouse is insufficient. Input is selected
at boot. The experiment also makes COM1 output bounded, tolerates missing
PIT ticks by polling and can use an already active direct framebuffer.
No QEMU exit-port write is needed to end the session.

## One ISO

`pythos-portable-world.iso` · 17,268,736 bytes · SHA-256
`ddb5b31e2da228546bd26605970f8d93e4e85072dda1fdca36dd95e3c73eb7a7`

`py -3 -B scripts/test-portable-world.py` built and ran
`run-7e33906a5cd9` on the pinned code. Windows, rustc 1.93.1,
Python 3.14.7, QEMU 11.0.50 (v11.0.0-12631-g54e84cdc7a) and x86-64 OVMF.
Each run records the actual command. No retargeting between guests.
Run `py -3 -B scripts/test-portable-world.py --iso <path>` with the retained
ISO to repeat. A single case may also be named with `--case`.

| Case | Observation |
| --- | --- |
| ps2, restart | i440fx with no xHCI or data drive. Translated input, clean start and a second blank boot. |
| usb, mixed | Q35 without i8042. High-speed HID on one port or behind a mouse in the scan order. The mouse and keyboard shared ID 0627:0001. Only the keyboard interface passed. |
| nvme | Unrelated writable controller present, keyboard on another port. Original test bytes remained intact. |
| second | Mouse on the first controller. Keyboard on a second NEC xHCI at root port 14. Two vCPUs exposed, 4 GiB and CPU max. The guest uses its boot CPU. |
| removable | The exact ISO was the sole boot medium on emulated USB mass storage. The keyboard shared its controller. OVMF read the USB disk, then the native world worked. |
| no-pit | No i8042 or PIT. Recorded POLL_WITHOUT_TICK, USB interactions and normal end. |
| full-speed | 256 MiB, Virtio VGA and full-speed USB keyboard with i8042 also present. USB selected. |
| bridge | Controller on bus 1 behind a PCIe root port. |
| ps2-fallback | USB mouse skipped and PS/2 keyboard acknowledged. |
| no-keyboard | Only a mouse. Explicit interface rejection, no PS/2 reply, visible diagnostic and no session. |
| disks | Writable SATA, eMMC and Virtio fixtures together. All bytes unchanged. |
| no-uart, stuck-uart | Two supplemental runs without a UART, the latter with COM1 status held at zero. PS/2 device traffic and four screens matched the serial control. |

On each of 12 interactive serial runs, external W, 1, D, 3, C, T, B, F, H,
0 produced ten protected worker returns. The exact edit sequence was place
1, place 2, bind 1 to 2, use 1 with 2 and set arrival. Expected final
position (1000, -1000) mm, two objects, revision five and focus 2.
All 14 positive runs produced identical full-frame hashes at each of the
four stages, with four distinct images. The remaining case is the explicit denial.

QEMU device traces and serial-write bytes share one event stream. The
harness requires the full serial suffix, exact handoff markers and no
traced storage operation from the final loader memory map marker onward.
Before that boundary OVMF and loader traffic is allowed. Backend read
operation counts before the session included 20 on SATA, 20 on NVMe,
15 on Virtio and zero on eMMC. The USB boot medium had 34 backend reads.
Backend read, write and flush counters stayed fixed across interaction,
including the silent runs. Disks were independently compared by SHA-256.
No eMMC command was observed even pre-handoff, so the eMMC fixture does
not positively calibrate that particular command trace. Firmware may
access hardware, and native controller setup can reset other USB devices.

## Failures retained

- `run-009317d045fe` booted the original WD world r4
  (SHA-256 `96296e23c7f13bf33db4235ca898e7f4ccbb4c31bfc0fd11023b151de20dd63f`).
  The expected CONTROLLER_ABSENT failure located the restriction past
  firmware exit. No historical ISO was overwritten.
- `run-c0736d570a33` exposed a host read ending in a partial READY line.
  The completed guest line was valid. Consume only newline-terminated
  records. On the same bytes `run-4227ceb67815` passed the PS/2 interaction
  and lacked USB input. The early observer waited until timeout despite the
  input diagnostic. The final observer classifies that outcome explicitly.
- The malformed-descriptor test initially admitted zero configuration
  value at offset 5. The new bounds reject that and other unusable keyboard
  descriptors. The first USB build `run-11d2b1b3c59c` also exposed the
  decoder constructor's old feature dependency. `run-22425b971f27`
  passed USB, mixed, no-keyboard and NVMe after those fixes.
- `run-50a616c430b8` stopped at WORLD_TIMER with PIT removed. The existing
  drivers are polled. Sleeping indefinitely for a missing interrupt was
  the problem. `run-63c28969ba93` exercised the polling fallback.
- The exploratory QEMU cpu_out trace was empty and supplies no proof.
  `run-1a186407b3ec` booted with COM1 absent but stalled with a permanently
  busy line status. Both stages now bound the wait and latch off a missing
  diagnostic. `run-dde85c9e74ef` passed both cases.
- `run-6fb65ed45cc7` showed that only firmware had enabled PS/2 scanning.
  The trace uses decimal 244. Rechecking the original trace after fixing
  numeric parsing still found no native enable. `run-c338da637ddf`
  checked native enable and ACK. The active-mode host fixture failed
  before the display fix. It now accepts usable 800 by 600 with padded
  stride and rejects undersized or unusable buffers.
- The strict lint rejected a constant empty optional store. The portable
  path now constructs the blank frame directly. A negative combined build
  initially produced extra type errors alongside its explicit rejection.
  The final negative check reports the intended error alone.
- The first Windows pytest run and a focused replay failed while creating
  temporary files with the sandbox ACL. The same 388 items passed with
  normal Windows temporary-folder access. Both runs are retained.

## Regressions and limits

The existing `test-nvme-world-usb.py` first hit its unchanged 90-second
limit during simultaneous builds and emulation. In
`target/kai-world/native/nvme-usb-world-55fce0b6` there were 43 accepted
inputs, the last a bind at sequence 42. The runner explicitly timed out
after 90.3 seconds. No completed boot was counted. The standard isolated
rerun `nvme-usb-world-a324b210` passed, including 45 inputs, ring wraps,
write bounds and restart recovery. It rebuilt a different ISO, so the
first failed ISO was also replayed on a fresh fixture with the same test
and limits. Its SHA-256 is
`7b2b601d68a88185021ba54b860b8f80ef1933ae9cd116cfe370f49c51292b88`.
The one-off adapter in `checks/replay-iso.py` supplies the retained ISO
in place of the build step and leaves the assertions unchanged.
`nvme-usb-world-b3cf228c` passed. Both solo first-boot serial spans
were about 46 seconds. This is consistent with contention. The logs do
not identify a specific host cause or prove that timeouts cannot recur.

Existing local QEMU scripts passed for boot, persistent storage, world
session, NVMe world, NVMe USB world, graph window, native terminal, vault
pulse and Kai vault boot. These are local regression checks. The terminal
and the other experiments were not added to the portable image.

On the pinned implementation, `cargo fmt --all -- --check` and strict
Clippy checks for both portable targets passed. `cargo test --workspace`
reported 1,388 passes. Additional configurations passed (927 core tests
with portable-world and no defaults, 5 boot tests with portable-world
and 170 shared tests with world-session-proof). These suites overlap.
`py -3 -B -m pytest tests` passed all 388 items with normal Windows access.
The combined NVMe profile is rejected at compile time, and the standalone
builder refused to reuse a populated output directory.

The copied ISO was exercised again with `--iso` from the workspace artifact
directory in `run-9aa3872992c5`. All 15 cases passed again, with the same
four framebuffer hashes across all positive cases and both runs.
All 57 captures, including the diagnostic, match across runs.

This does not establish arbitrary PC support. Remaining bounds include
unsigned x86-64 UEFI, usable memory and the current mapping limits, a
direct writable 32-bit framebuffer of at least 600 by 400, and a supported
input path. The direct path currently considers the first 32 root ports
of eligible memory-enabled xHCI functions within the existing 16-entry
USB report and controller register and DMA limits. It does not traverse
hubs. No hot-plug or secondary keyboard after selection was tested.
The fallback polls translated i8042 input. Polling without a PIT tick
uses more idle CPU. Firmware and controller reset behavior can differ on
hardware. Secure Boot, a persistent capacity grant and a complete vault
running in RAM remain outside these tests.
