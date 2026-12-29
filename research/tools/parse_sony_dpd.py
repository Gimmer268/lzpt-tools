#!/usr/bin/env python3
"""Decode the Sony 0x9209 extended-property blob and diff snapshots.

The body is the gphoto2 Sony DPD layout, not a generic PTP DPD:
  u32 count, u32 reserved, then `count` variable-length property records.
  Each record starts with:
    u16 code, u16 datatype, u8 get/set, u8 is-enabled,
    default, current, u8 form, form payload

All multi-byte integers are little-endian.  Enumeration counts are u16;
arrays have a u32 element count.  Strings use the PTP UCS-2 representation.
"""

from __future__ import annotations

import argparse
import json
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any


SCALAR = {
    0x0001: ("i8", "<b"),
    0x0002: ("u8", "<B"),
    0x0003: ("i16", "<h"),
    0x0004: ("u16", "<H"),
    0x0005: ("i32", "<i"),
    0x0006: ("u32", "<I"),
    0x0007: ("i64", "<q"),
    0x0008: ("u64", "<Q"),
}
STR = 0xFFFF
ARRAY_MASK = 0x4000

PROPERTY_NAMES = {
    0x5004: "CompressionSetting",
    0x5005: "WhiteBalance",
    0x5007: "FNumber",
    0x500A: "FocusMode",
    0x500B: "ExposureMeteringMode",
    0x5010: "ExposureBiasCompensation",
    0x5013: "StillCaptureMode",
    0xD201: "DRangeOptimize",
    0xD203: "ImageSize",
    0xD20D: "ShutterSpeed",
    0xD20E: "BatteryLevelIndicator",
    0xD20F: "ColorTemp",
    0xD210: "CCFilter",
    0xD211: "AspectRatio",
    0xD213: "FocusFound",
    0xD214: "Zoom",
    0xD215: "ObjectInMemory",
    0xD217: "AELockIndication",
    0xD218: "BatteryLevel",
    0xD219: "SensorCrop",
    0xD21B: "PictureEffect",
    0xD21C: "ABFilter",
    0xD21D: "MovieRecordingState",
    0xD21E: "ISO",
    0xD21F: "FELockIndication",
    0xD221: "LiveViewStatus",
    0xD2C1: "ShutterHalfRelease",
    0xD2C2: "ShutterRelease",
    0xD2C3: "AELButton",
    0xD2C5: "ReleaseLock",
    0xD2C7: "RequestOneShooting",
    0xD2C8: "MovieRecButtonHold",
    0xD2C9: "FELButton",
}


class DecodeError(ValueError):
    pass


@dataclass
class Reader:
    data: bytes
    off: int = 0

    def take(self, n: int) -> bytes:
        if n < 0 or self.off + n > len(self.data):
            raise DecodeError(f"need {n} bytes at {self.off:#x}, have {len(self.data):#x}")
        out = self.data[self.off:self.off + n]
        self.off += n
        return out

    def u8(self) -> int:
        return self.take(1)[0]

    def u16(self) -> int:
        return struct.unpack("<H", self.take(2))[0]

    def u32(self) -> int:
        return struct.unpack("<I", self.take(4))[0]


def unpack_string(r: Reader) -> str:
    # PTP string: one-byte character count, then UCS-2 (NUL included).
    start = r.off
    n = r.u8()
    if n == 0:
        return ""
    raw = r.take(2 * max(0, n - 1))
    try:
        return raw.decode("utf-16-le", "replace").rstrip("\0")
    except Exception as exc:
        raise DecodeError(f"bad string at {start:#x}: {exc}") from exc


def unpack_value(r: Reader, dtype: int) -> Any:
    if dtype == STR:
        return unpack_string(r)
    if dtype & ARRAY_MASK:
        base = dtype & ~ARRAY_MASK
        n = r.u32()
        if n > 65536:
            raise DecodeError(f"implausible array count {n} at {r.off - 4:#x}")
        return [unpack_value(r, base) for _ in range(n)]
    if dtype not in SCALAR:
        raise DecodeError(f"unsupported datatype {dtype:#06x} at {r.off:#x}")
    _, fmt = SCALAR[dtype]
    return struct.unpack(fmt, r.take(struct.calcsize(fmt)))[0]


def unpack_record(r: Reader) -> dict[str, Any]:
    start = r.off
    code = r.u16()
    dtype = r.u16()
    getset = r.u8()
    enabled = r.u8()
    default = unpack_value(r, dtype)
    current = unpack_value(r, dtype)
    form = r.u8()
    form_value: Any = None
    if form == 1:  # range
        form_value = {
            "min": unpack_value(r, dtype),
            "max": unpack_value(r, dtype),
            "step": unpack_value(r, dtype),
        }
    elif form == 2:  # enumeration
        n = r.u16()
        if n > 4096:
            raise DecodeError(f"implausible enum count {n} at {r.off - 2:#x}")
        form_value = [unpack_value(r, dtype) for _ in range(n)]
    elif form != 0:
        raise DecodeError(f"unsupported form {form} at {r.off - 1:#x}")
    return {
        "offset": start,
        "end": r.off,
        "code": code,
        "dtype": dtype,
        "getset": getset,
        "enabled": enabled,
        "default": default,
        "current": current,
        "form": form,
        "form_value": form_value,
        "raw": r.data[start:r.off].hex(),
    }


def parse_blob(blob: bytes) -> tuple[int, list[dict[str, Any]]]:
    if len(blob) < 8:
        raise DecodeError("short blob")
    count, reserved = struct.unpack_from("<II", blob)
    if count > 2048:
        raise DecodeError(f"implausible property count {count}")
    r = Reader(blob, 8)
    props = [unpack_record(r) for _ in range(count)]
    return reserved, props


def value_text(value: Any) -> str:
    if isinstance(value, list):
        vals = value
        suffix = f" ({len(vals)} values)"
        if len(vals) > 16:
            vals = vals[:16]
            suffix += ", truncated"
        return "[" + ", ".join(str(x) for x in vals) + "]" + suffix
    return repr(value)


def property_label(code: int) -> str:
    name = PROPERTY_NAMES.get(code)
    return f"0x{code:04x} {name}" if name else f"0x{code:04x}"


def summarize(path: Path) -> tuple[int, list[dict[str, Any]]]:
    reserved, props = parse_blob(path.read_bytes())
    print(f"{path}: reserved={reserved:#x}, {len(props)} records")
    for p in props:
        form = ""
        if p["form"] == 1:
            f = p["form_value"]
            form = f" range={f['min']}..{f['max']}/{f['step']}"
        elif p["form"] == 2:
            form = " enum=" + value_text(p["form_value"])
        print(
            f"  +{p['offset']:04x}..{p['end']:04x} {property_label(p['code'])} "
            f"type=0x{p['dtype']:04x} gs=0x{p['getset']:02x} en={p['enabled']} "
            f"default={value_text(p['default'])} current={value_text(p['current'])}{form}"
        )
    return reserved, props


def diff_files(paths: list[Path]) -> None:
    maps = []
    for path in paths:
        _, props = parse_blob(path.read_bytes())
        maps.append({p["code"]: p for p in props})
    codes = sorted(set().union(*(m.keys() for m in maps)))
    for code in codes:
        rows = [m.get(code) for m in maps]
        vals = [None if p is None else p["current"] for p in rows]
        forms = [None if p is None else p["form_value"] for p in rows]
        if len({json.dumps(v, sort_keys=True, ensure_ascii=False) for v in vals}) > 1:
            print(f"{property_label(code)} current: " + " -> ".join(
                "<missing>" if v is None else value_text(v) for v in vals
            ))
        if len({json.dumps(v, sort_keys=True, ensure_ascii=False) for v in forms}) > 1:
            print(f"{property_label(code)} form: " + " -> ".join(
                "<missing>" if v is None else value_text(v) for v in forms
            ))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--diff", action="store_true")
    args = ap.parse_args()
    if args.diff:
        diff_files(args.files)
    else:
        for path in args.files:
            summarize(path)


if __name__ == "__main__":
    main()
