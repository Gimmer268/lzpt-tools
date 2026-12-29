#!/usr/bin/env python3
"""Audit LZPT streams inside each decoded block without writing files."""

from __future__ import annotations

import argparse
import collections
import io
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import lzpt  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("container", type=pathlib.Path)
    args = ap.parse_args()
    data = args.container.read_bytes()
    block_log, toc, _ = lzpt.parse_container(data)
    block_size = 1 << block_log
    count_hist = collections.Counter()
    length_hist = collections.Counter()
    type_hist = collections.Counter()
    non_4096 = []
    encoded_oversize = []
    max_encoded = 0
    for index, (offset, size) in enumerate(toc):
        stream = io.BytesIO(data[offset:offset + size])
        chunks = []
        got = 0
        while got < block_size:
            pos = stream.tell()
            kind = stream.read(1)
            if not kind:
                break
            stream.seek(pos)
            chunk = lzpt.inflate_lz77(stream)
            if not chunk:
                break
            chunks.append(len(chunk))
            type_hist[kind[0]] += 1
            got += len(chunk)
        count_hist[len(chunks)] += 1
        length_hist.update(chunks)
        if len(chunks) != 16 or any(n != 4096 for n in chunks):
            non_4096.append((index, len(chunks), chunks[:24], got))
        max_encoded = max(max_encoded, size)
        if size > 129 * 512:
            encoded_oversize.append((index, size))
    print(f"blocks={len(toc)} block_size={block_size} max_encoded={max_encoded}")
    print("stream_count_histogram", dict(sorted(count_hist.items())))
    print("decoded_chunk_length_histogram", dict(sorted(length_hist.items())))
    print("stream_type_histogram", {hex(k): v for k, v in sorted(type_hist.items())})
    print(f"non_16x4096={len(non_4096)} examples={non_4096[:5]}")
    print(f"encoded_over_129sectors={len(encoded_oversize)} examples={encoded_oversize[:5]}")


if __name__ == "__main__":
    main()
