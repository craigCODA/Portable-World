#!/usr/bin/env python
"""Make a new experimental, RAM-only PythOS world ISO. No physical device access."""
import argparse
import hashlib
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build(directory):
    directory.mkdir(parents=True, exist_ok=False)
    esp = load("test-vault-pulse").build_artifacts(
        directory, "portable-world", worker_package="pythos-user-world-session",
        worker_features=("native",), worker_name=b"world-session.elf",
        principal=0x5059574F524C0001, build_dir=ROOT / "target/portable-world/build",
        release=True, boot_features=("portable-world",),
    )
    image = load("build-iso")
    files = {p.relative_to(esp).as_posix(): p.read_bytes() for p in esp.rglob("*") if p.is_file()}
    iso = directory / "pythos-portable-world.iso"
    contents = image.build_iso_bytes(image.build_esp_image(files), files)
    iso.write_bytes(contents)
    (directory / "SHA256SUMS.txt").write_text(
        f"{hashlib.sha256(contents).hexdigest()}  {iso.name}\n", encoding="ascii")
    return iso


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="new output directory (existing paths refused)")
    print(build(parser.parse_args().directory.resolve()))
