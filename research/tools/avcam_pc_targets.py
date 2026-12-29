#!/usr/bin/env python3
"""Find Thumb-2 ``ldr rN,[pc,#imm]; add rN,pc`` computed addresses.

The A7R2 image frequently references globals as a PC-relative literal offset
followed by ``add rN,pc``.  A raw aligned-word search therefore misses most
xrefs.  This scanner handles the common 16-bit LDR + ADD pair used by the ZIT
state accessors and optionally filters results to an address range.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path


BASE = 0x43541000
IMAGE = Path(os.environ.get("AVCAM_IMAGE", "av-cam.bin"))
CODE_LIMIT = 0x760000


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("low", type=lambda x: int(x, 0))
    ap.add_argument("high", type=lambda x: int(x, 0))
    args = ap.parse_args()
    image = IMAGE.read_bytes()
    hits: list[tuple[int, int, int, int]] = []
    for off in range(0, CODE_LIMIT - 4, 2):
        insn = image[off] | (image[off + 1] << 8)
        # ADD Rd, PC (T2, high-register form): 0x4478..0x447f.
        if (insn & 0xFFF8) != 0x4478:
            continue
        rd = insn & 7
        add_va = BASE + off
        pc = (add_va + 4) & ~3
        # The literal load is immediately before the ADD in this firmware;
        # keep a small window to tolerate an interleaved simple instruction.
        for load_off in range(off - 2, max(1, off - 24), -2):
            load = image[load_off] | (image[load_off + 1] << 8)
            if (load & 0xF800) == 0x4800 and (load & 7) == rd:
                # LDR Rt,[PC,#imm8*4] (T1): 01001ttt iiiiiiii.
                imm = (load & 0xFF) << 2
            elif (
                load == 0xF8DF
                and load_off + 4 <= off
                and ((image[load_off + 2] | (image[load_off + 3] << 8)) >> 12) == rd
            ):
                # LDR.W Rt,[PC,#imm12] (T3), U=1.
                second = image[load_off + 2] | (image[load_off + 3] << 8)
                imm = second & 0xFFF
            else:
                continue
            load_va = BASE + load_off
            lit_va = ((load_va + 4) & ~3) + imm
            lit_off = lit_va - BASE
            if not 0 <= lit_off <= len(image) - 4:
                break
            delta = int.from_bytes(image[lit_off:lit_off + 4], "little")
            target = (pc + delta) & 0xFFFFFFFF
            if args.low <= target <= args.high:
                hits.append((add_va, load_va, target, load_off))
            break
    for add_va, load_va, target, _ in hits:
        print(
            f"add_pc=0x{add_va:08x} ldr=0x{load_va:08x} "
            f"target=0x{target:08x}"
        )
    print(f"{len(hits)} computed references in 0x{args.low:x}..0x{args.high:x}")


if __name__ == "__main__":
    main()
