#!/usr/bin/env python
"""Boot one unchanged experimental ISO across PC arrangements in QEMU."""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import socket
import subprocess
import time
import uuid

import launcher_click

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "target" / "portable-world"
WORLD = "PYTHOS:WORLD:"
ENTER = b"PYTHOS:LOADER:ENTER"
MAP = b"PYTHOS:LOADER:MEMORY_MAP_READY"
EXIT = b"PYTHOS:LOADER:EXIT_BOOT_SERVICES_OK"
TRACE = ("serial_write", "ide_bus_exec_cmd", "ide_atapi_cmd", "ide_atapi_cmd_read",
         "ahci_port_write", "pci_nvme_mmio_write", "pci_nvme_admin_cmd", "pci_nvme_io_cmd",
         "usb_msd_cmd_submit", "virtio_blk_handle_read", "virtio_blk_handle_write",
         "sdhci_send_command", "sdcard_read_block", "sdcard_write_block")
USB = ("usb", "mixed", "nvme", "second", "removable", "no-pit", "full-speed", "bridge")
SILENT = ("no-uart", "stuck-uart")
CASES = ("ps2", *USB, "ps2-fallback", "no-keyboard", "disks", "restart", *SILENT)
KEYS = ("w", "1", "d", "3", "c", "t", "b", "f", "h")


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_traffic(folder, case):
    # Count transmitted bytes and device commands in the same QEMU trace.
    # The interval before the first EXIT byte is ambiguous. Require silence
    # there too. Do not classify firmware reads as PythCore reads.
    serial = (folder / "com1.log").read_bytes()
    stream = bytearray()
    operations = []
    keyboard_commands = []
    for line in (folder / "trace.log").read_text().splitlines():
        name = line.split(" ", 1)[0]
        if name == "ps2_write_keyboard":
            keyboard_commands.append((len(stream), line))
            continue
        assert name in TRACE, line[:160]
        if name == "serial_write":
            match = re.fullmatch(r"serial_write \[0x([0-9a-f]+)\] <- 0x([0-9a-f]+)", line)
            assert match, line
            if int(match[1], 16) == 0:
                stream.append(int(match[2], 16))
        else:
            operations.append((len(stream), name, line))
    for marker in (ENTER, MAP, EXIT):
        assert stream.count(marker) == serial.count(marker) == 1, marker
    assert stream[stream.index(ENTER):] == serial[serial.index(ENTER):], "incomplete trace"
    assert stream.index(ENTER) < stream.index(MAP) < stream.index(EXIT)
    if case not in USB and case != "no-keyboard":
        assert any(stream.index(EXIT) < pos <= stream.index(b"PYTHOS:WORLD:PS2_POLLING")
                   and int(line.rsplit(" ", 1)[1], 0) == 0xf4
                   for pos, line in keyboard_commands), keyboard_commands[-5:]
    for pos, _, command in operations:
        assert pos < stream.index(MAP), f"storage traffic at or after handoff: {command}"
    early = Counter(kind for _, kind, _ in operations)
    if case == "removable":
        assert early["usb_msd_cmd_submit"] and not early["ide_atapi_cmd_read"], early
    else:
        assert early["ide_atapi_cmd_read"], "no optical calibration"
    assert bool(early["pci_nvme_admin_cmd"]) == (case == "nvme"), early
    if case == "disks":
        assert early["virtio_blk_handle_read"] and early["ahci_port_write"], early
    return {"before_final_map": dict(early), "final_map_or_later": 0}


def wait(folder, process, marker, count=1, timeout=35):
    deadline = time.monotonic() + timeout
    path = folder / "com1.log"
    while time.monotonic() < deadline:
        # A UART file can end midway through a marker or its fields.
        contents = path.read_bytes() if path.exists() else b""
        lines = contents.rpartition(b"\n")[0].decode(errors="replace").splitlines()
        if any(line.startswith(("PYTHOS:PANIC", WORLD + "ERROR:")) for line in lines):
            raise AssertionError(f"guest failed before {marker}: {lines[-5:]}")
        if WORLD + "INPUT_UNAVAILABLE" in lines and marker != WORLD + "INPUT_UNAVAILABLE":
            raise AssertionError("keyboard missing")
        if sum(line.startswith(marker) for line in lines) >= count:
            return lines
        if process.poll() is not None:
            raise AssertionError(f"unexpected exit or reset {process.returncode}: {lines[-5:]}")
        time.sleep(0.03)
    raise TimeoutError(f"waiting for {marker} {count}: {lines[-5:]}")


def image(qemu, path):
    qemu.request_screendump(path)
    magic, size, depth, pixels = path.read_bytes().split(b"\n", 3)
    w, h = map(int, size.split())
    assert magic == b"P6" and depth == b"255" and len(pixels) == w * h * 3
    assert w >= 600 and h >= 400
    return pixels[100*w*3:-100*w*3]


def block_stats(qemu, folder, stage):
    # The command trace spans the handoff. These separate backend counters
    # also cover interactive boots without any serial device or markers.
    with socket.create_connection(("127.0.0.1", qemu.QMP_PORT), timeout=5) as sock, \
            sock.makefile("rb") as stream:
        assert "QMP" in qemu.read_qmp_message(stream)
        launcher_click._qmp_send(stream, sock, {"execute": "qmp_capabilities"})
        records = launcher_click._qmp_send(stream, sock, {"execute": "query-blockstats"})["return"]
    stats = {
        item["device"]: {key: value for key, value in item["stats"].items()
                         if key.endswith(("_bytes", "_operations"))}
        for item in records if item.get("device")
    }
    (folder / f"block-{stage}.json").write_text(json.dumps(stats, indent=2))
    assert any(values["rd_operations"] for values in stats.values()), "no block backend calibration"
    return stats


def exercise(qemu, folder, process, case):
    if case == "no-keyboard":
        lines = wait(folder, process, WORLD + "INPUT_UNAVAILABLE")
        assert not any("USB_KEYBOARD_READY" in line or line.startswith(WORLD + "READY") for line in lines)
        assert lines.index(EXIT.decode()) < lines.index(WORLD + "RAM_ONLY")
        assert lines.index(WORLD + "USB_SKIP:CONFIG_INTERRUPT_IN_MISSING") < lines.index(
            WORLD + "PS2_SKIP:PS/2 controller unavailable") < lines.index(WORLD + "INPUT_UNAVAILABLE")
        assert len(set(image(qemu, folder / "unavailable.ppm"))) > 2
        return block_stats(qemu, folder, "stopped")
    lines = wait(folder, process, WORLD + "READY")
    before = block_stats(qemu, folder, "ready")
    ready = WORLD + "READY revision:0 objects:0 x:0 z:0 heading:0 selected:0 target:0 focus:0"
    assert lines.count(ready) == 1, lines[-2:]
    assert lines.index(EXIT.decode()) < lines.index(WORLD + "BOOT") < lines.index(ready)
    assert lines.count(WORLD + "RAM_ONLY") == 1 and lines.index(WORLD + "RAM_ONLY") < lines.index(ready)
    usb = case in USB
    assert (WORLD + "USB_KEYBOARD_READY" in lines) == usb
    assert (WORLD + "POLL_WITHOUT_TICK" in lines) == (case == "no-pit")
    if case == "full-speed":
        assert "PYTHOS:CORE:USB_XHCI_PROBE:XHCI_ADDRESS_PORT_SPEED=0x0000000000000001" in lines
    elif case == "bridge":
        assert "PYTHOS:CORE:USB_XHCI_PROBE:BUS=0x0000000000000001" in lines
    elif case == "second":
        assert WORLD + "USB_CANDIDATE=0x000000000000000E" in lines
    if not usb:
        assert WORLD + "PS2_POLLING" in lines
    if case in ("mixed", "second", "ps2-fallback"):
        assert any(line.startswith(WORLD + "USB_SKIP:") for line in lines), lines[-8:]
    empty = image(qemu, folder / "ready.ppm")
    for i, key in enumerate(KEYS, start=1):
        launcher_click.press_qcode_keys([key], qmp_port=qemu.QMP_PORT)
        lines = wait(folder, process, "PYTHOS:CORE:USER_MODE:RETURN", i, 8)
        if i == 1:
            wait(folder, process, WORLD + "FRAME revision:0 objects:0 x:0 z:-1000", timeout=8)
            walked = image(qemu, folder / "walked.ppm")
            assert walked != empty, "no visible motion"
    wait(folder, process, WORLD + "FRAME revision:5 objects:2 x:1000 z:-1000", timeout=8)
    assert image(qemu, folder / "authored.ppm") != walked, "objects invisible"
    launcher_click.press_qcode_keys(["0"], qmp_port=qemu.QMP_PORT)
    lines = wait(folder, process, WORLD + "EXIT", timeout=8)
    assert lines.count("PYTHOS:CORE:USER_MODE:RETURN") == len(KEYS) + 1
    if usb:
        assert lines.index(WORLD + "USB_QUIESCED", lines.index(ready)) < lines.index(WORLD + "EXIT")
    assert not any("RESTORED" in line or "flags:1" in line for line in lines)
    edits = [line.split(" sequence:")[0] + " " + line.split(" operation:")[1]
             for line in lines if line.startswith(WORLD + "EDIT ")]
    assert edits == [WORLD + f"EDIT revision:{n} {edit}" for n, edit in enumerate((
        "place actor:1 target:0", "place actor:2 target:0", "bind actor:1 target:2",
        "use actor:1 target:2", "arrival actor:0 target:0"), 1)], edits
    assert WORLD + "FRAME revision:4 objects:2 x:1000 z:-1000 heading:0 selected:1 target:2 focus:2" in lines
    image(qemu, folder / "end.ppm")
    return before


def without_uart(qemu, folder, process):
    # Supplemental check. Match the serial-verified run, including the final
    # screen, and record independent device reads of the injected keystrokes.
    for frame, keys in (("ready", ()), ("walked", KEYS[:1]), ("authored", KEYS[1:]), ("end", ("0",))):
        target = folder / (frame + ".ppm")
        expected = digest(folder.parent / "ps2" / target.name)
        for key in keys:
            launcher_click.press_qcode_keys([key], qmp_port=qemu.QMP_PORT)
        deadline = time.monotonic() + (20 if not keys else 8)
        while True:
            time.sleep(0.2)
            assert process.poll() is None, "unexpected guest exit or reset"
            qemu.request_screendump(target)
            if digest(target) == expected:
                break
            if time.monotonic() >= deadline:
                raise TimeoutError(f"did not match serial control at {frame}")
        if frame == "ready":
            before = block_stats(qemu, folder, "ready")
    return before


def boot(qemu, folder, iso, case):
    folder.mkdir()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        qemu.QMP_PORT = probe.getsockname()[1]
    machine = "pc" if case in ("ps2", "restart", *SILENT) else "q35"
    if (case in USB and case != "full-speed") or case == "no-keyboard":
        machine += ",i8042=off"
    if case == "no-pit":
        machine += ",pit=off"
    args = [qemu.find_qemu(None), *qemu.qemu_firmware_args(qemu.find_ovmf(None)),
            "-machine", machine, "-m", {"mixed": "1024M", "second": "4096M", "full-speed": "256M"}.get(case, "512M"),
            "-cpu", "max" if case == "second" else "qemu64", "-smp", "2" if case == "second" else "1",
            "-display", "none", "-nic", "none",
            "-no-reboot", "-serial", "none" if case in SILENT else "file:com1.log",
            "-qmp", f"tcp:127.0.0.1:{qemu.QMP_PORT},server=on,wait=off",
            "-trace", "events=events", "-D", "trace.log"]
    if case == "stuck-uart":
        # Model a permanently busy COM1 line status register.
        args += ["-chardev", "null,id=stuck", "-device", "isa-debugcon,iobase=0x3fd,readback=0,chardev=stuck"]
    if case != "removable":
        args += ["-drive", f"if=ide,format=raw,media=cdrom,readonly=on,file={iso}", "-boot", "order=d"]
    if case in USB or case in ("no-keyboard", "ps2-fallback"):
        if case == "bridge":
            args += ["-device", "pcie-root-port,id=downstream,chassis=1",
                     "-device", "qemu-xhci,id=hc,bus=downstream"]
        else:
            args += ["-device", "qemu-xhci,id=hc"]
        if case == "full-speed":
            args += ["-vga", "none", "-device", "virtio-vga"]
        if case in ("mixed", "no-keyboard", "ps2-fallback", "second"):
            args += ["-device", "usb-mouse,bus=hc.0,port=1"]
        if case == "removable":
            args += ["-drive", f"if=none,format=raw,readonly=on,id=stick,file={iso}",
                     "-device", "usb-storage,drive=stick,bus=hc.0,port=1,bootindex=1"]
        if case == "second":
            args += ["-device", "nec-usb-xhci,id=second,p2=8,p3=8",
                     "-device", "usb-kbd,bus=second.0,port=6"]
        elif case == "full-speed":
            args += ["-device", "usb-kbd,bus=hc.0,port=4,usb_version=1"]
        elif case == "bridge":
            args += ["-device", "usb-kbd,bus=hc.0,port=1"]
        elif case in USB:
            port = {"usb": 1, "mixed": 3, "nvme": 2, "removable": 4, "no-pit": 2}[case]
            args += ["-device", f"usb-kbd,bus=hc.0,port={port}"]
    disks = {}
    if case == "nvme":
        disks = {"other": "nvme,serial=UNRELATED-EXPERIMENT"}
    elif case == "disks":
        args += ["-device", "sdhci-pci,id=sd"]
        disks = {"sata": "ide-hd,bus=ide.2", "emmc": "emmc,bus=sd-bus",
                 "virtio": "virtio-blk-pci,disable-modern=on,disable-legacy=off"}
    before = {}
    for name, device in disks.items():
        disk = folder / f"{name}.img"
        disk.write_bytes(hashlib.sha256(name.encode()).digest() * (1024 * 1024))
        before[disk.name] = digest(disk)
        args += ["-drive", f"file={disk.name},id={name},if=none,format=raw",
                 "-device", f"{device},drive={name}"]
    events = TRACE + ("ps2_write_keyboard",)
    if case in SILENT:
        events += ("ps2_read_data", "ps2_put_keycode")
    (folder / "events").write_text("\n".join(events) + "\n", encoding="ascii")
    (folder / "command.json").write_text(json.dumps(args, indent=2))
    with (folder / "qemu.log").open("w") as log:
        process = subprocess.Popen(args, cwd=folder, stdout=log, stderr=subprocess.STDOUT)
        try:
            if case in SILENT:
                counters = without_uart(qemu, folder, process)
            else:
                counters = exercise(qemu, folder, process, case)
            after = block_stats(qemu, folder, "end")
            assert counters == after, f"block operations during {case}"
            for name in disks:
                assert after[name]["wr_operations"] == 0, f"writes to {name}"
            qemu.run_qmp_commands(({"execute": "quit"},))
            assert process.wait(timeout=10) == 0, case
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)
    if case in SILENT:
        trace = (folder / "trace.log").read_text()
        assert "serial_write" not in trace
        codes = re.findall(r"ps2_put_keycode .* keycode 0x([a-f0-9]+)", trace)
        # Set 2 make, release prefix, break. The controller translates these
        # into the bytes consumed by the existing physical decoder.
        expected = [item for code in "1d 16 23 26 21 2c 32 2b 33 45".split()
                    for item in (code, "f0", code)]
        assert codes[-len(expected):] == expected, codes[-len(expected):]
        active = trace[trace.index("keycode 0x1d"):]
        assert active.count("ps2_read_data") >= 2 * len(KEYS) + 1
        assert not any(line.split(" ", 1)[0] in TRACE for line in active.splitlines())
        result = {"control": "ps2", "matching_frames": 4, "ps2_reads": trace.count("ps2_read_data")}
    else:
        result = check_traffic(folder, case)
    result["unchanged_block_counters"] = sorted(counters)
    if before:
        assert {name: digest(folder / name) for name in before} == before, "unrelated device modified"
        result["unchanged_sha256"] = before
    return result


def main():
    if not __debug__:
        raise SystemExit("Requires Python assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--case", choices=CASES, action="append")
    args = parser.parse_args()
    root = TARGET / ("run-" + uuid.uuid4().hex[:12])
    root.mkdir(parents=True)
    print(f"Evidence in {root}", flush=True)
    iso = args.iso.resolve() if args.iso else load("build-portable-world").build(root / "image")
    sha = digest(iso)
    report = {"iso": str(iso), "sha256": sha, "cases": {}}
    print(f"ISO {iso} SHA256 {sha}", flush=True)
    qemu = load("run-qemu")
    cases = list(dict.fromkeys(args.case or CASES))
    if set(cases).intersection(SILENT) or "restart" in cases:
        cases = ["ps2"] + [case for case in cases if case != "ps2"]
    for case in cases:
        print(f"Booting {case}", flush=True)
        assert digest(iso) == sha
        report["cases"][case] = boot(qemu, root / case, iso, case)
        if case == "restart" and "ps2" in report["cases"]:
            for frame in ("ready.ppm", "authored.ppm"):
                assert digest(root / "ps2" / frame) == digest(root / "restart" / frame), frame
        assert digest(iso) == sha
        (root / "results.json").write_text(json.dumps(report, indent=2))
    print(f"PYTHOS_PORTABLE_WORLD_OK {root}")


if __name__ == "__main__":
    main()
