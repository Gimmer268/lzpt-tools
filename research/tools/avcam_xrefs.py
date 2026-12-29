#!/usr/bin/env python3
"""Find direct Thumb branches/calls and literal-word references to a VA."""

from __future__ import annotations

import argparse
import os
import struct
from pathlib import Path

import capstone


BASE = 0x43541000
IMAGE = Path(os.environ.get("AVCAM_IMAGE", "av-cam.bin"))
CODE_LIMIT = 0x760000


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("targets", type=lambda value: int(value, 0), nargs="+")
    parser.add_argument("--no-branches", action="store_true")
    parser.add_argument("--no-words", action="store_true")
    args = parser.parse_args()
    image = IMAGE.read_bytes()
    wanted = set(args.targets)
    if not args.no_words:
        print("== aligned little-endian words ==")
        for target in sorted(wanted):
            needle = struct.pack("<I", target)
            offsets = []
            at = 0
            while True:
                at = image.find(needle, at, CODE_LIMIT)
                if at < 0:
                    break
                if at % 4 == 0:
                    offsets.append(at)
                at += 1
            print(f"0x{target:08x}: {len(offsets)}")
            for offset in offsets[:100]:
                print(f"  file 0x{offset:06x}  VA 0x{BASE + offset:08x}")

    if args.no_branches:
        return
    md = capstone.Cs(
        capstone.CS_ARCH_ARM,
        capstone.CS_MODE_THUMB | capstone.CS_MODE_LITTLE_ENDIAN,
    )
    md.detail = True
    found: dict[int, list[tuple[int, str]]] = {target: [] for target in wanted}
    for offset in range(0, CODE_LIMIT, 2):
        first = image[offset] | (image[offset + 1] << 8)
        second = image[offset + 2] | (image[offset + 3] << 8)
        # Thumb-2 BL / B.W: first halfword 11110..., second halfword
        # starts with 11 (BL) or 10 (B.W).
        if (first & 0xF800) != 0xF000 or (second & 0x8000) == 0:
            continue
        insns = md.disasm(image[offset : offset + 4], BASE + offset, count=1)
        for insn in insns:
            if insn.size != 4:
                continue
            if not insn.mnemonic.startswith(("bl", "b.")):
                continue
            try:
                target = int(insn.op_str.lstrip("#"), 16)
            except ValueError:
                continue
            target &= ~1
            if target in found:
                found[target].append((BASE + offset, insn.mnemonic))
    print("\n== direct Thumb branches/calls ==")
    for target in sorted(wanted):
        hits = found[target]
        print(f"0x{target:08x}: {len(hits)}")
        for address, mnemonic in hits[:160]:
            print(f"  0x{address:08x}  {mnemonic}")


if __name__ == "__main__":
    main()
