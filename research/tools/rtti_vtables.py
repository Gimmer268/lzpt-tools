#!/usr/bin/env python3
"""Locate Itanium RTTI class descriptors and pointer tables in av-cam.bin."""

from __future__ import annotations

import argparse
import os
import re
import struct
from pathlib import Path


BASE = 0x43541000
IMAGE = Path(os.environ.get("AVCAM_IMAGE", "av-cam.bin"))
RTTI = Path(os.environ.get("AVCAM_RTTI", str(IMAGE) + ".rtti.txt"))


def word(image: bytes, va: int) -> int:
    off = va - BASE
    return struct.unpack_from("<I", image, off)[0]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pattern", nargs="+")
    args = ap.parse_args()
    image = IMAGE.read_bytes()
    wanted = [re.compile(p, re.I) for p in args.pattern]
    for line in RTTI.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split("\t", 2)
        if len(parts) < 3:
            continue
        off_s, label, mangled = parts
        if not any(p.search(label) for p in wanted):
            continue
        name_off = int(off_s, 16)
        name_va = BASE + name_off
        needle = struct.pack("<I", name_va)
        typeinfos: list[int] = []
        at = 0
        while True:
            at = image.find(needle, at)
            if at < 0:
                break
            # A class type_info has the name pointer as its second word.
            if at >= 4 and at % 4 == 0:
                typeinfos.append(BASE + at - 4)
            at += 1
        print(f"{label}  name=0x{name_va:08x}  typeinfos={[hex(x) for x in typeinfos]}")
        for ti in typeinfos:
            tn = struct.pack("<I", ti)
            at = 0
            vtables: list[int] = []
            while True:
                at = image.find(tn, at)
                if at < 0:
                    break
                vtables.append(BASE + at)
                at += 1
            print(f"  refs to typeinfo 0x{ti:08x}: {[hex(x) for x in vtables]}")
            # Itanium primary vtable: typeinfo pointer is address point - 4.
            for at in vtables:
                print(
                    f"    around 0x{at:08x}: "
                    + " ".join(hex(word(image, at + i * 4)) for i in range(-2, 8))
                )


if __name__ == "__main__":
    main()
