#!/usr/bin/env python3
"""Find direct memory operands at a structure displacement in av-cam.bin."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import capstone


BASE = 0x43541000
IMAGE = Path(os.environ.get("AVCAM_IMAGE", "av-cam.bin"))
CODE_LIMIT = 0x760000


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("disp", type=lambda value: int(value, 0))
    parser.add_argument("--start", type=lambda value: int(value, 0), default=BASE)
    parser.add_argument(
        "--end", type=lambda value: int(value, 0), default=BASE + CODE_LIMIT
    )
    parser.add_argument("--stores-only", action="store_true")
    args = parser.parse_args()

    image = IMAGE.read_bytes()
    md = capstone.Cs(
        capstone.CS_ARCH_ARM,
        capstone.CS_MODE_THUMB | capstone.CS_MODE_LITTLE_ENDIAN,
    )
    md.detail = True
    lo = max(0, args.start - BASE)
    hi = min(len(image), args.end - BASE)
    matches: list[tuple[int, capstone.CsInsn, str, int, int]] = []
    for offset in range(lo & ~1, hi, 2):
        instructions = md.disasm(image[offset : offset + 4], BASE + offset, count=1)
        for insn in instructions:
            if insn.size != 4 and offset + 2 < hi:
                continue
            for operand in insn.operands:
                try:
                    mem = operand.mem
                except Exception:
                    continue
                if mem is None or mem.disp != args.disp or insn.reg_name(mem.base) == "pc":
                    continue
                if args.stores_only and not insn.mnemonic.startswith("str"):
                    continue
                if not insn.mnemonic.startswith(("ldr", "str")):
                    continue
                base_reg = insn.reg_name(mem.base)
                write_reg = ""
                if insn.mnemonic.startswith("str") and insn.operands:
                    write_reg = insn.reg_name(insn.operands[0].reg)
                matches.append((offset, insn, base_reg, mem.disp, write_reg))
    print(f"{len(matches)} matches for [reg,#0x{args.disp:x}]")
    for offset, insn, base_reg, _, write_reg in matches:
        suffix = f" value={write_reg}" if write_reg else ""
        print(
            f"0x{BASE + offset:08x}  {insn.bytes.hex():<8} "
            f"{insn.mnemonic:<7} {insn.op_str:<28} base={base_reg}{suffix}"
        )


if __name__ == "__main__":
    main()
