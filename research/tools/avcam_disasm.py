#!/usr/bin/env python3
"""Small read-only disassembler for the linked A7R2 av-cam image.

Examples:
    python work/avcam_disasm.py 0x4394ccbc 160
    python work/avcam_disasm.py 0x4394ccbc 160 --arm
    python work/avcam_disasm.py 0x43717f38 220 --thumb

Addresses are virtual addresses in the linked image (base 0x43541000).
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import capstone


BASE = 0x43541000
IMAGE = Path(os.environ.get("AVCAM_IMAGE", "av-cam.bin"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("address", type=lambda value: int(value, 0))
    parser.add_argument("count", type=int, nargs="?", default=80)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--thumb", action="store_true")
    mode.add_argument("--arm", action="store_true")
    args = parser.parse_args()

    image = IMAGE.read_bytes()
    offset = args.address - BASE
    if not 0 <= offset < len(image):
        raise SystemExit(f"address 0x{args.address:x} is outside the image")
    if args.arm:
        cs_mode = capstone.CS_MODE_ARM
        adjustment = offset & ~3
    elif args.arm is False or offset & 1:
        cs_mode = capstone.CS_MODE_THUMB
        adjustment = offset & ~1
    else:
        cs_mode = capstone.CS_MODE_THUMB
        adjustment = offset
    md = capstone.Cs(
        capstone.CS_ARCH_ARM,
        cs_mode | capstone.CS_MODE_LITTLE_ENDIAN,
    )
    md.detail = True
    address = BASE + adjustment
    code = image[adjustment:]
    printed = 0
    for insn in md.disasm(code, address):
        text = f"0x{insn.address:08x}: {insn.bytes.hex():<10} {insn.mnemonic:<8} {insn.op_str}"
        literals: list[str] = []
        for operand in insn.operands:
            try:
                mem = operand.mem
            except Exception:
                continue
            if mem is None or insn.reg_name(mem.base) != "pc":
                continue
            literal_address = ((insn.address + 4) & ~3) + mem.disp
            literal_offset = literal_address - BASE
            if 0 <= literal_offset <= len(image) - 4:
                value = int.from_bytes(
                    image[literal_offset : literal_offset + 4], "little"
                )
                literals.append(f"literal@0x{literal_address:08x}=0x{value:08x}")
        if literals:
            text += "  ; " + ", ".join(literals)
        print(text)
        printed += 1
        if printed >= args.count:
            break


if __name__ == "__main__":
    main()
