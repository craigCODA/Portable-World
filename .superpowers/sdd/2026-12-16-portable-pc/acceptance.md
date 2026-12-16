# Portable PC experiment · 16 December 2026 UTC

The owner invoked local implementation and testing of experimental builds that
other people can boot. Base 97c2957087f4bcfcef5f9696450a3c7fabaa3d8d.
This trial exercises the existing editable world. Keep the original images
and their identity and write checks intact. No new permanent architecture,
publisher, boot ABI, installer, disk preparation or migration.

## Evidence required before calling this a local pass

* Produce one optical UEFI image for x86-64 PCs. Hash it. Boot those same
  bytes after changing the hardware arrangements, without rebuilding or
  supplying a target file. Retain the normal handoff through ExitBootServices,
  the protected world worker, session input and validation of edits.
* Reach a visible, usable world without a data drive. Exercise a translated
  keyboard with no USB controller, a direct xHCI HID boot keyboard with
  i8042 absent, another port with a non-keyboard present, and an unrelated
  attached disk. Vary memory and machine configuration. A non-keyboard
  alone must never be accepted as a keyboard. Give a visible explanation
  if no supported input path can be established.
* Prove interaction via external key input, ordered handoff and worker
  return markers, validated coordinates, prop placement, a standing anchor,
  binding and use with expected identities, and changed framebuffer pixels.
  Show that edits are temporary on the screen. Restart and observe a fresh
  blank world. An unacknowledged timeout, panic, reset or screenshot alone
  is a failure.
* The experimental path must initiate no storage I/O, assign no storage
  capability and require no drive. Check independent emulator command traces
  across handoff in addition to serial logs and byte-compare disposable
  attached media. Separate firmware traffic from native code. Do not claim
  firmware will never access devices.
* Retain negative runs and discoveries, the build inputs, logs, screenshots,
  hash and rerun instructions. Run local regression checks including the
  existing world and USB routes. Give the exact tested scope and outstanding
  physical acceptance. No writing to real devices, deployment or publication.
