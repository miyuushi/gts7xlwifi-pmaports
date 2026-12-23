#!/usr/bin/env python3
"""Rewrite a packaged T970 BOOT image with this system's pmOS UUIDs.

The boot image contains a complete kernel + initramfs and an Android boot
header v2.  Its cmdline is not part of the boot header's content hash, and
the Samsung boot shim gets its memory map and ramdisk position from the ABL.
So after an APK builds a fixed image, the on-device writer can safely replace
the pmos_* command-line parameters with the ones this installation actually
booted with.  No partition is touched here.

usage: gts7xlwifi-patch-cmdline.py IMAGE OUTPUT [--cmdline-file FILE]
"""
import argparse
import struct
from pathlib import Path

CMDLINE_OFF, CMDLINE_SIZE = 64, 512
EXTRA_OFF, EXTRA_SIZE = 608, 1024
CMDLINE_MAX = CMDLINE_SIZE - 1 + EXTRA_SIZE - 1


def fail(msg):
    raise SystemExit(f"gts7xlwifi-patch-cmdline: {msg}")


def get_cmdline(img: bytes) -> str:
    parts = (img[CMDLINE_OFF:CMDLINE_OFF + CMDLINE_SIZE],
             img[EXTRA_OFF:EXTRA_OFF + EXTRA_SIZE])
    return b"".join(p.split(b"\0", 1)[0] for p in parts).decode("ascii")


def set_cmdline(img: bytearray, cmdline: str):
    raw = cmdline.encode("ascii")
    if len(raw) > CMDLINE_MAX:
        fail(f"cmdline too long ({len(raw)} > {CMDLINE_MAX})")
    head, tail = raw[:CMDLINE_SIZE - 1], raw[CMDLINE_SIZE - 1:]
    img[CMDLINE_OFF:CMDLINE_OFF + CMDLINE_SIZE] = head.ljust(CMDLINE_SIZE, b"\0")
    img[EXTRA_OFF:EXTRA_OFF + EXTRA_SIZE] = tail.ljust(EXTRA_SIZE, b"\0")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("image")
    ap.add_argument("output")
    ap.add_argument("--cmdline-file", default="/proc/cmdline")
    args = ap.parse_args()

    image = Path(args.image).read_bytes()
    if image[:8] != b"ANDROID!":
        fail(f"{args.image}: not an Android boot image")
    if struct.unpack_from("<I", image, 40)[0] != 2:
        fail(f"{args.image}: not an Android boot image header v2")

    current = Path(args.cmdline_file).read_text().split()
    current_pmos = {}
    for word in current:
        if word.startswith("pmos_") and "=" in word:
            key, value = word.split("=", 1)
            current_pmos[key] = word
    for required in ("pmos_root_uuid", "pmos_boot_uuid"):
        if required not in current_pmos:
            fail(f"{args.cmdline_file} has no {required}=...")

    old = get_cmdline(image).split()
    out, seen = [], set()
    for word in old:
        key = word.split("=", 1)[0] if "=" in word else word
        if key in current_pmos:
            if key not in seen:
                out.append(current_pmos[key])
                seen.add(key)
        else:
            out.append(word)
    for key in sorted(current_pmos):
        if key not in seen:
            out.append(current_pmos[key])
    cmdline = " ".join(out)
    patched = bytearray(image)
    set_cmdline(patched, cmdline)

    # Keep kernel, ramdisk, DTB and footer byte-identical; only header cmdline
    # fields and the surrounding NUL padding may differ.
    assert len(patched) == len(image)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(patched)
    print(f"gts7xlwifi-patch-cmdline: {cmdline}")


if __name__ == "__main__":
    main()
