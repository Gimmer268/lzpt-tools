#!/usr/bin/env python3
"""Execute av-cam's 0x43b8d016 on synthetic banks and inspect its 4x4 matrix."""

from __future__ import annotations

import json
import os
import pathlib
import struct
import sys


from unicorn import (  # noqa: E402
    Uc,
    UC_ARCH_ARM,
    UC_HOOK_CODE,
    UC_MODE_LITTLE_ENDIAN,
    UC_MODE_THUMB,
    UC_PROT_ALL,
    UcError,
)
from unicorn.arm_const import (  # noqa: E402
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_R9,
    UC_ARM_REG_SP,
)


BASE = 0x43541000
IMAGE = pathlib.Path(os.environ.get("AVCAM_IMAGE", "av-cam.bin"))
STACK = 0x50000000
SCRATCH = 0x52000000
OUTPUT = SCRATCH + 0x1000
BANKS = [SCRATCH + 0x2000 + i * 0x100 for i in range(3)]
SENTINEL = 0x5F000000


def u32(uc, address: int) -> int:
    return struct.unpack("<I", uc.mem_read(address, 4))[0]


def put_u32(uc, address: int, value: int) -> None:
    uc.mem_write(address, struct.pack("<I", value & 0xFFFFFFFF))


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

    hooks = {0x43B8CB84: "subbuffer_ptr"}

    def hook_code(uc, address, _size, _user):
        if address in hooks:
            lr = uc.reg_read(UC_ARM_REG_LR)
            bank = uc.reg_read(UC_ARM_REG_R0)
            index = uc.reg_read(UC_ARM_REG_R1)
            bank_index = BANKS.index(bank) if bank in BANKS else 99
            if address == 0x43B8CB84:
                result = SCRATCH + 0x40000 + bank_index * 0x1000 + index * 0x100
            uc.reg_write(UC_ARM_REG_R0, result)
            uc.reg_write(UC_ARM_REG_PC, lr)
        elif address in (SENTINEL, SENTINEL | 1):
            uc.emu_stop()

    mu.hook_add(UC_HOOK_CODE, hook_code)

    scenarios = {
        "plain_111": [(1, 0x100, [32, 0, 0, 0]), (1, 0x200, [36, 0, 0, 0]), (1, 0x300, [40, 0, 0, 0])],
        "real_non4_type6": [(6, 0x100, [32, 0, 0, 0]), (6, 0x200, [36, 0, 0, 0]), (6, 0x300, [40, 0, 0, 0])],
        "multi_440": [(4, 0x100, [32, 36, 40, 44]), (4, 0x200, [48, 52, 56, 60]), None],
    }
    results = {}
    for scenario, banks in scenarios.items():
        pointer_matrix = [[0] * 4 for _ in range(4)]
        size_matrix = [[0] * 4 for _ in range(4)]
        for bank_index, spec in enumerate(banks):
            mu.mem_write(OUTPUT, b"\x00" * 0x100)
            if spec is not None:
                kind, total_bytes, parts = spec
                put_u32(mu, BANKS[bank_index] + 0x10, total_bytes)
                put_u32(mu, BANKS[bank_index] + 0x14, kind)
                for part_index, part_size in enumerate(parts):
                    put_u32(
                        mu,
                        BANKS[bank_index] + 0x18 + part_index * 4,
                        part_size,
                    )
                bank_handle = BANKS[bank_index]
            else:
                bank_handle = 0
            mu.reg_write(UC_ARM_REG_SP, STACK - 0x100)
            mu.reg_write(UC_ARM_REG_LR, SENTINEL | 1)
            mu.reg_write(UC_ARM_REG_R0, OUTPUT)
            mu.reg_write(UC_ARM_REG_R1, bank_handle)
            mu.reg_write(UC_ARM_REG_R2, bank_index)
            try:
                mu.emu_start(0x43B8D017, SENTINEL | 1, count=10000)
            except UcError as exc:
                print(
                    f"unicorn error pc=0x{mu.reg_read(UC_ARM_REG_PC):08x}: {exc}",
                    file=sys.stderr,
                )
                return 1
            for row in range(4):
                pointer_matrix[row][bank_index] = u32(
                    mu, OUTPUT + 4 + row * 0x10 + bank_index * 4
                )
                size_matrix[row][bank_index] = u32(
                    mu, OUTPUT + 0x44 + row * 0x10 + bank_index * 4
                )
        results[scenario] = {
            "types": [item[0] if item else None for item in banks],
            "pointer_presence": [
                [int(value != 0) for value in row] for row in pointer_matrix
            ],
            "size_matrix_dwords": size_matrix,
        }

    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
