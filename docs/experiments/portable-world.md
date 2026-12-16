# PythOS portable world trial

One experimental x86-64 UEFI build of the editable half acre. Every boot starts
blank. **Edits live in RAM and disappear on restart.** No PythOS partition,
storage target file, receiver identity or specific USB port is required.

## Try it

Use the ISO with an existing UEFI boot setup that accepts unsigned images.
If using a Ventoy drive, copy the ISO under a new name and select it from the
UEFI boot menu. One laptop booted this build with Ventoy 1.1.17 in UEFI
mode using **Boot in normal mode**. The built-in keyboard worked for walking,
turning and placing objects. Other machines may behave differently.
There is no installation or disk preparation step. Connect a keyboard directly
before boot. If an input check fails, the last USB and PS/2 checks stay on
screen. Record the text or take a photo.

Use **W A S D** to walk and **Q E** to turn. Tap **W 1 D 3 C T B F** in
order from a blank world. This places a prop and an anchor, selects the prop,
targets the anchor, binds them and uses the relationship. Look for two
objects, revision 4 and focus 2. **H** changes the arrival in this session.
**0** ends the session and halts. Restart the PC to leave or try again.

## Boundaries

- Use an x86-64 UEFI PC with a directly writable 32-bit graphics mode at
  least 600 by 400 and enough usable RAM for the existing loader and worker.
  The loader prefers 1024 by 768. An already usable firmware mode can work.
- The trial looks for a directly attached USB HID boot keyboard on a
  supported, memory-enabled xHCI controller, then tries a translated i8042
  keyboard that acknowledges scanning. The first successful path is used.
  Attach before boot. USB hubs, hot-plug, Bluetooth and I²C keyboards are
  outside this test. If no timer tick arrives, polling uses more CPU at idle.
- Firmware and a boot manager can access storage before control passes to
  PythOS. The loader reads its boot files. The native world opens no disk
  and grants no storage access. Initializing xHCI can reset other devices on
  that controller. This experimental image has no hardware safety certification.
- This option affects the world trial only. Existing persistent images retain
  their target and write checks. There is no fallback from a failed persistent
  boot into this session.

## From the experiment checkout

Use the repository Rust toolchain with the x86_64-unknown-uefi and
x86_64-unknown-none targets, Python 3, and QEMU with x86-64 OVMF for tests.
The output directory must be new. Each test run creates a separate evidence
directory in `target/portable-world`.

```powershell
py -3 -B scripts/build-portable-world.py target/my-world-01
py -3 -B scripts/test-portable-world.py --iso target/my-world-01/pythos-portable-world.iso
```

Omit `--iso` to build and test in one command. The test uses one SHA-256
across configurations. It verifies input and accepted edits against serial
markers, compares framebuffer contents, checks QEMU device traces and block
counters, and hashes disposable media. Cases without a UART compare against
a serial-verified control and independently trace keyboard traffic. The
removable case presents the same ISO as a read-only USB disk to OVMF.

The worker, invocation and reply formats, session identity, event queue and
frame validation come from the existing world proof. This build keeps the
validated frame for the session instead of opening a persistent store.
Controller limits, ordering and diagnostics are local experimental choices.
