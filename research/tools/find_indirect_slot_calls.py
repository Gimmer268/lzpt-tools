#!/usr/bin/env python3
"""Find Thumb indirect calls through a vtable-like slot offset."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import capstone


BASE = 0x43541000
IMAGE = Path(os.environ.get("AVCAM_IMAGE", "av-cam.bin"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slot", type=lambda s: int(s, 0))
    ap.add_argument("--start", type=lambda s: int(s, 0), default=BASE)
    ap.add_argument("--end", type=lambda s: int(s, 0), default=BASE + 0x760000)
    args = ap.parse_args()
    image = IMAGE.read_bytes()
    md = capstone.Cs(
        capstone.CS_ARCH_ARM,
        capstone.CS_MODE_THUMB | capstone.CS_MODE_LITTLE_ENDIAN,
    )
    md.detail = True
    lo = max(0, args.start - BASE)
    hi = min(len(image), args.end - BASE)
    for offset in range(lo & ~1, hi, 2):
        insns = list(md.disasm(image[offset:offset + 20], BASE + offset, count=5))
        if len(insns) < 2:
            continue
        first = insns[0]
        if not first.mnemonic.startswith("ldr") or len(first.operands) < 2:
            continue
        try:
            mem = first.operands[1].mem
        except Exception:
            continue
        if mem is None or mem.disp != args.slot or first.reg_name(mem.base) == "pc":
            continue
        loaded_reg = first.reg_name(first.operands[0].reg)
        for later in insns[1:4]:
            if later.mnemonic == "blx" and loaded_reg in later.op_str:
                print(
                    f"0x{first.address:08x}: {first.mnemonic} {first.op_str}"
                    f" -> 0x{later.address:08x}: {later.mnemonic} {later.op_str}"
                )
                break
            # A write to the loaded register ends this candidate.
            if later.regs_access()[1] and any(
                later.reg_name(reg) == loaded_reg for reg in later.regs_access()[1]
            ):
                break


if __name__ == "__main__":
    main()
