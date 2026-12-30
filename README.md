# lzpt-tools

Encoder **and** in-place editor for Sony camera **LZPT** images — the piece that
was missing from every public tool.

> **CRITICAL HARDWARE-STRUCTURE WARNING (confirmed on A7R2, 2026-12-30).** Software round-trip
> decoding is not sufficient to prove a repacked `nflasha15` is bootable.
> Independent hardware-tested CXD90014 work reports that the LDEC expects
> each 64 KiB page as **16 independent 4096-byte substreams**, with `0x0F`
> literal fallback when a 4096-byte piece cannot compress smaller. A single
> `0xF0` stream for the whole 64 KiB page can decode in software yet fail on
> the camera with `-EIO`. The current `lzpt.py pack()` path emits one packed
> stream per 64 KiB block and has only been software-round-trip tested.
> **Do not flash its output.** `lzpt_inplace.py` preserves the original stream
> layout and is unaffected by this warning. See
> [External scan 2026-12-29](research/docs/external-scan-20261229.md) and the
> independent source below.

For a short standalone explanation with reproducible examples, see
[LZPT-512-AND-SUBSTREAMS.md](LZPT-512-AND-SUBSTREAMS.md).

The 16×4 KiB LDEC constraint is documented by
[`highscrren-dotcom/cxd90014-a6000-mods`](https://github.com/highscrren-dotcom/cxd90014-a6000-mods)
and its CXD90014 report in
[`ma1co/Sony-PMCA-RE#778`](https://github.com/ma1co/Sony-PMCA-RE/issues/778).
The A6000 project supplied the hardware failure report. The host then audited
four stock ILCE-7RM2 containers locally: every one of 5,686 pages is exactly
16 decoded 4096-byte substreams, and the largest encoded page is exactly
129×512 bytes. Thus the layout is now confirmed on our target A7R2 as well.
Run [`tools/audit_substreams.py`](tools/audit_substreams.py) to reproduce it.
All CXD90014 flashing should remain blocked until `pack()` emits this layout.

An LZPT (magic `TPZL`) image is a flash-partition image split into 64 KiB
blocks, each compressed as one or more LZ77 streams. Sony ships several camera
partitions this way (`nflasha3` = the imaging side, `nflasha7`, `nflasha15`, …).

Existing public code can only *decode* them:

* `ma1co/fwtool.py` — decoder only ("`lz77` is a decompressor, there is no encoder")
* `unlzpt.c` (nex-hack / personal-view wiki) — decoder only
* `fwtool v07b12` (2014, nex-hack) — decoder only, and its own help says
  *"Further versions of fwtool will repack lower levels not implemented yet"*
  while its TODO list still reads *"v07: implement repacking of tar, lzpt"*

This project adds the encoder, and documents the one rule it has to obey.

For the broader, sanitized ILCE-7RM2 calibration/defect-correction and
runtime-tooling investigation, see **[A7R2-RESEARCH.md](A7R2-RESEARCH.md)**.
That document separates camera-verified observations from static analysis,
unverified candidates and retired dead ends.

Public handoff materials:

* [SYSTEM-ARCHITECTURE.md](SYSTEM-ARCHITECTURE.md) — corrected A7R2 execution
  architecture: Linux PREEMPT_RT, the μITRON-compatible LIRO task layer,
  `av-cam.bin` ORIL v4 and the user-space pthread/UIPC side;
* [CLAIMS.md](CLAIMS.md) — confidence boundaries for architecture, AF
  comparisons, fixed-pixel mechanisms, emulation, UIPC and SWD claims;
* [research/README.md](research/README.md) — full reading order, corrected
  conclusions and links to the detailed notes;
* [research/tools/README.md](research/tools/README.md) — firmware/PTP analysis
  and emulator utilities;
* [probes/uipc/README.md](probes/uipc/README.md) — the direct JNI probe that
  successfully queried the camera-side adjustment service;
* [PUBLICATION-MANIFEST.md](PUBLICATION-MANIFEST.md) — what is published and
  what is deliberately withheld for privacy, copyright or safety.

## The rule: every block offset and size must be a multiple of 512

Rebuilding an image re-compresses blocks, which changes their offsets and
sizes. The camera's NAND driver refuses to read a compressed block that is not
512-byte aligned, and then the camera does not boot:

```
[LDEC WARN]Offset for lded_read should be 0, current = 32, please check img
[ERR] LDEC request error : -1 (retry)
[LDEC ERR]mumin_devif_wait_trans : -10004
UDM: bdev_transfer() Line 183: read error: err = -1, pos = 17946112, size = 16384, xferred = 0
```

That is the driver complaining about exactly the misalignment in the repacked
container. It is a bit test — from `kmod/nand.ko` (ARM, `mumin_lzp.c`), the
field is masked with `0x1FF` and reported if non-zero:

```asm
0x1e58  ldr   r2, [r2, sb]         ; the offset field
0x1e60  lsl   r5, r2, #0x17
0x1e68  lsr   r5, r5, #0x17        ; r5 = r2 & 0x1FF
0x1e70  cmp   r5, #0
0x1e80  beq   0x1ea8               ; zero -> carry on
0x1e84  ldr   r0, [pc, #0x638]     ; else print "Offset for lded_read should be 0, current = %d"
0x1e88  mov   r1, r5               ; %d = r2 & 0x1FF
```

Two consequences worth knowing:

* **Software round-trip tests do not catch this.** `fwtool`'s decoder accepts
  blocks at any offset, so a broken container can decode perfectly and still
  brick the camera. `lzpt.pack()` asserts the invariant instead.
* Sony's own images satisfy it everywhere: 418/418 blocks in the ILCE-7RM2
  `nflasha3`, 99/99 in the ILCE-6300 `nflasha7`.

## The second invariant, and the same rule in WBI images

[INVARIANTS.md](INVARIANTS.md) collects both rules in one place:

* **Keep the block table and the total size identical to the stock image.**
  Nothing enforces this, but it is what makes an interrupted write survivable:
  with an unchanged table, every byte on flash during the write belongs to a valid
  container (each block is either the old or the new data, and the table itself is
  byte-identical) - the property `lzpt_inplace.py` is built around.
* **WBI images (`nflasha5`, magic `WBI1`) follow the same 512 idea**, with the twist
  that their sections are concatenated with no padding, so one odd size shifts every
  later section off the grid. Measured on ILCE-7RM2 (1531 sections) and ILCE-6300
  (1635 sections): zero unaligned, and both sum checks hold exactly
  (`sum(size) == dataSize`, `sum(osize) == oDataSize`).

It also lists what is *not* an invariant, so nobody asserts something the stock
images themselves violate - notably, the last block's `offset + size` is larger
than the file size in Sony's own containers.
## Usage

```console
$ python lzpt.py check  nflasha3
blocks            : 418 (block size 65536)
file size         : 12778256
unaligned offsets : 0
unaligned sizes   : 0
verdict           : aligned (accepts)

$ python lzpt.py unpack nflasha3 nflasha3.fsimg      # decode
$ python lzpt.py pack   nflasha3.fsimg out.bin --ref nflasha3   # encode
```

`pack` keeps the header reserved bytes (`0x10..0x17`) from `--ref`, pads every
block to 512 bytes, and refuses to return a container that is not 512-aligned or
that fails its own round-trip decode.

Editing without recompressing:

```console
$ python lzpt_inplace.py scan  nflasha3 nflasha3.fsimg 24
safe in-place patch targets (>=24 bytes, all literal, never referenced): 43
  0x01520b73 len= 46 b'#1 SMP PREEMPT RT Wed Feb 18 17:59:53 JST 2015'
  ...

$ python lzpt_inplace.py probe nflasha3 nflasha3.fsimg 0x1520b73 46
$ python lzpt_inplace.py patch nflasha3 nflasha3.fsimg "<old>" "<new>" --out out.bin
```

An output byte is either a *literal* (the byte sits in the stream, patchable) or
a *match* copy (not patchable), and patching a region that a later match read
from would propagate the change elsewhere. `lzpt_inplace.py` tracks both and
verifies that the patched container decodes to exactly the original image with
exactly the intended bytes changed — no recompression, container size and all
block offsets untouched, so the 512 rule cannot be violated.

## Verification

Full logs (synthetic tests and three real images): [VERIFICATION.md](VERIFICATION.md).
Summary on real firmware:

| image | blocks | our decoder vs fwtool | our encoder | alignment | round-trip | fwtool.py decodes ours |
|---|---|---|---|---|---|---|
| ILCE-7RM2 `nflasha3` | 418 | identical | 11,951,616 B (0.935× stock) | 0 unaligned | byte-identical | yes |
| ILCE-6300 `nflasha3` | 419 | identical | 12,013,056 B (0.935× stock) | 0 unaligned | byte-identical | yes |
| ILCE-6300 `nflasha7` | 99 | identical | 3,129,856 B (0.935× stock) | 0 unaligned | byte-identical | yes |

`tools/verify_against_sony.py` re-runs all of it, including the cross-check with
fwtool.py's independent decoder. `tests/test_lzpt.py` covers synthetic data
(zeros, text, random, repetitive, multi-block) with no Sony files needed.

## Appendix: the debug serial port

[SERIAL.md](SERIAL.md) records what was measured on the camera's MULTI terminal during the same
investigation: which contact carries the 115200 8N1 console, which are GND, and — just as
importantly — which ones were never identified. Short version: one contact is verified, the rest
is a voltage table, not an identification.

## Warning

This tool produces a *container*, not a flashable update package. Flashing
modified firmware can brick the camera, and a camera that fails before mounting
its root filesystem cannot be recovered over USB — it needs the flash chip to be
read and written directly. Keep a full NAND dump before you experiment.

## Credits

* [ma1co/fwtool.py](https://github.com/ma1co/fwtool.py) — the format was
  reverse-engineered from its decoder and its `lzpt.py` reader (MIT).
* nex-hack / [personal-view wiki](https://www.personal-view.com/faqs/sony-hack/lzpt)
  — the original LZPT description and `unlzpt.c`.
* The 512-byte invariant, the serial log above and the `nand.ko` disassembly
  come from a bricked ILCE-7RM2 and are documented here for the first time.

## License

MIT
