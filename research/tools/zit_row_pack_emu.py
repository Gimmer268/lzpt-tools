#!/usr/bin/env python3
"""End-to-end emulation of 0x43b8d016 matrix -> 0x43a66e78 row packing."""

from __future__ import annotations

import os
import pathlib
import struct
import sys


from unicorn import Uc, UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_LITTLE_ENDIAN, UC_MODE_THUMB, UC_PROT_ALL
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1,
    UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R9, UC_ARM_REG_SP,
)


BASE = 0x43541000
IMAGE = pathlib.Path(os.environ.get("AVCAM_IMAGE", "av-cam.bin"))
STACK, SCRATCH, SENTINEL = 0x50000000, 0x52000000, 0x5F000000
OUTPUT, BANKS, PACKMEM = SCRATCH + 0x1000, [SCRATCH + 0x2000 + i * 0x100 for i in range(3)], SCRATCH + 0x20000
BLOCK_BASES = [0x4000, 0x6000, 0x8000, 0xA000]
BLOCK_CAP = 0x800


def put_u32(mu, address, value):
    mu.mem_write(address, struct.pack("<I", value & 0xFFFFFFFF))


def main() -> int:
    image = IMAGE.read_bytes()
    mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_LITTLE_ENDIAN)
    mu.mem_map(BASE, (len(image) + 0xFFF) & ~0xFFF, UC_PROT_ALL)
    mu.mem_write(BASE, image)
    mu.mem_map(STACK - 0x100000, 0x100000, UC_PROT_ALL)
    mu.mem_map(SCRATCH, 0x100000, UC_PROT_ALL)
    mu.mem_map(SENTINEL, 0x1000, UC_PROT_ALL)
    mu.mem_write(SENTINEL, b"\x00\xbf")
    mu.reg_write(UC_ARM_REG_R9, BASE)

    def stub(address, lr, return_value=0):
        mu.reg_write(UC_ARM_REG_R0, return_value)
        mu.reg_write(UC_ARM_REG_PC, lr)

    def hooks(uc, address, _size, _user):
        if address == SENTINEL or address == SENTINEL | 1:
            uc.emu_stop()
        elif address == 0x43B8CB84:
            bank, index = uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1)
            bank_index = BANKS.index(bank) if bank in BANKS else 99
            stub(address, uc.reg_read(UC_ARM_REG_LR), SCRATCH + 0x80000 + bank_index * 0x1000 + index * 0x100)
        elif address == 0x43B7F9C8:
            stub(address, uc.reg_read(UC_ARM_REG_LR), PACKMEM)
        elif address in (0x43C2ABDA, 0x43C2AB90):
            stub(address, uc.reg_read(UC_ARM_REG_LR), 0)
        elif address == 0x43A5EB80:
            dst, src, count = (uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
            uc.mem_write(dst, bytes(uc.mem_read(src, count)))
            stub(address, uc.reg_read(UC_ARM_REG_LR), dst)

    mu.hook_add(UC_HOOK_CODE, hooks)

    # Build the real 4x4 pointer/length matrix for real type-4 banks.
    mu.mem_write(OUTPUT, b"\x00" * 0x100)
    for bank_index, spec in enumerate(((4, [3, 2, 1, 4]), (4, [5, 1, 2, 1]), None)):
        bank = BANKS[bank_index]
        if spec is not None:
            kind, parts = spec
            put_u32(mu, bank + 0x10, sum(parts) * 4)
            put_u32(mu, bank + 0x14, kind)
            for i, value in enumerate(parts):
                put_u32(mu, bank + 0x18 + 4 * i, value)
            handle = bank
        else:
            handle = 0
        mu.reg_write(UC_ARM_REG_SP, STACK - 0x100)
        mu.reg_write(UC_ARM_REG_LR, SENTINEL | 1)
        for reg, value in ((UC_ARM_REG_R0, OUTPUT), (UC_ARM_REG_R1, handle), (UC_ARM_REG_R2, bank_index)):
            mu.reg_write(reg, value)
        mu.emu_start(0x43B8D017, SENTINEL | 1, count=20000)

    # Source marker bytes are chosen equal to their logical dword index.
    for bank_index in range(2):
        for row in range(4):
            source = SCRATCH + 0x80000 + bank_index * 0x1000 + row * 0x100
            part_words = (3, 2, 1, 4) if bank_index == 0 else (5, 1, 2, 1)
            for i in range(part_words[row]):
                put_u32(mu, source + i * 4, 0x10000000 * (bank_index + 1) + row * 0x1000 + i)

    mu.mem_write(PACKMEM, b"\xAA" * 0x10000)
    rows = []
    row_lengths = [
        (3, 2, 1, 4)[row] + (5, 1, 2, 1)[row] for row in range(4)
    ]
    for row in range(4):
        mu.reg_write(UC_ARM_REG_SP, STACK - 0x200)
        mu.reg_write(UC_ARM_REG_LR, SENTINEL | 1)
        mu.reg_write(UC_ARM_REG_R0, SCRATCH + 0x600)  # any manager pointer
        mu.reg_write(UC_ARM_REG_R1, row)
        mu.reg_write(UC_ARM_REG_R2, OUTPUT + 4 + row * 0x10)
        mu.reg_write(UC_ARM_REG_R3, OUTPUT + 0x44 + row * 0x10)
        mu.emu_start(0x43A66E79, SENTINEL | 1, count=50000)
        base = PACKMEM + BLOCK_BASES[row]
        words = list(struct.unpack("<12I", bytes(mu.mem_read(base, 48))))
        rows.append({
            "row": row,
            "total_words": row_lengths[row],
            "first_10_words_hex": [f"{w:08x}" for w in words[:10]],
            "first_10_words": words[:10],
            "zero_padding_starts_after_total": all(
                w == 0xFFFFFFFF
                for w in words[
                    row_lengths[row] : min(len(words), row_lengths[row] + 4)
                ]
            ),
        })
    for item in rows:
        print(item)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
