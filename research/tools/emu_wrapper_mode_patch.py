#!/usr/bin/env python3
"""Offline check of the two-byte choice made by 0x43ba6a24.

This never writes the firmware image on disk and never talks to the camera.
It executes only the wrapper body in Unicorn, stubbing 0x43718df8 to return
zero, and observes whether r6 becomes the ``read_mode`` input 2 or 1.
"""

from __future__ import annotations

import os
from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_LITTLE_ENDIAN, UC_MODE_THUMB, Uc
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_R6, UC_ARM_REG_SP


BASE = 0x43541000
IMAGE = Path(os.environ.get("AVCAM_IMAGE", "av-cam.bin"))
PATCH_VA = 0x43BA6A34
PATCH = bytes.fromhex("012600bf00bf00bf")


def run(image: bytes, predicate_return: int) -> int:
    u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_LITTLE_ENDIAN)
    u.mem_map(0x43500000, 0x01000000)
    u.mem_write(BASE, image)
    u.mem_map(0x20000000, 0x20000)
    u.reg_write(UC_ARM_REG_SP, 0x20010000)
    # The bx-lr stub preserves r0, so this is the predicate's return value.
    u.reg_write(UC_ARM_REG_R0, predicate_return)
    u.reg_write(UC_ARM_REG_LR, 0x123)
    # The wrapper calls this predicate before the selection.  Its zero return
    # is the startup/static state observed in the image.
    u.mem_write(0x43718DF8, b"\x70\x47")  # bx lr
    seen: list[int] = []
    trace: list[int] = []

    def stop(uc: Uc, address: int, size: int, user_data: object) -> None:
        if len(trace) < 32:
            trace.append(address)
        if address in (0x43BA6A3C, 0x43BA6A3D):
            seen.append(uc.reg_read(UC_ARM_REG_R6))
            uc.emu_stop()

    u.hook_add(UC_HOOK_CODE, stop)
    u.emu_start(0x43BA6A2D, 0x43BA6A40)
    if not seen:
        raise RuntimeError(f"wrapper did not reach selection result; trace={[hex(x) for x in trace]}")
    return seen[0]


def main() -> None:
    original = bytearray(IMAGE.read_bytes())
    patched = bytearray(original)
    offset = PATCH_VA - BASE
    patched[offset:offset + len(PATCH)] = PATCH
    for original_image, label in ((bytes(original), "original"), (bytes(patched), "candidate")):
        for predicate in (0, 1):
            result = run(original_image, predicate)
            print(f"{label} predicate={predicate}: read_mode input r6={result}")


if __name__ == "__main__":
    main()
