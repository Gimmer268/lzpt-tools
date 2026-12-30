# A7R2 research archive

This directory preserves the useful, non-device-specific material from an
ILCE-7RM2 (α7R II, CXD90014) investigation. Start with the concise
[`../A7R2-RESEARCH.md`](../A7R2-RESEARCH.md); use the files here when
reproducing or extending the work.

## What is solid

- Corrected execution architecture (2026-12-30): stock A7R2 evidence shows a
  Linux 3.0.27 `PREEMPT RT` host, Sony's `liro.ko` μITRON-compatible task layer
  carried by real-time kernel threads, and `av-cam.bin` as an ORIL v4 image
  loaded and entered by LIRO. User-space OSAL is backed by pthreads. See
  [`../SYSTEM-ARCHITECTURE.md`](../SYSTEM-ARCHITECTURE.md).
- LZPT 512-byte alignment and in-place editing: see the repository root.
- Sony `GetAllExtDevicePropInfo` snapshots and decoded fields: the public PTP
  data exposes no active defect-table selector.
- Extreme-gain dark-field observation: 39 persistent clusters in idle;
  36 disappear during stable half-press; release restores the old set.
- Direct JNI UIPC access to the normal adjustment service works; see
  [`../probes/uipc`](../probes/uipc).
- Static firmware addresses and emulator checks refer to the ILCE-7RM2 FW4.01
  `av-cam.bin` with SHA-256
  `a7ba80fca928a77c47d6b99c8f64660992d9f59f4a0852ead1d715aaa1e8b417`,
  linked at `0x43541000`.

The repaired camera currently runs content equivalent to official 4.01 with
its FDAT version label set to 4.02. Its Backup calibration properties survived
that update. The original nine idle-visible points have **not** been stably
removed.

## Reading order

1. [`../A7R2-RESEARCH.md`](../A7R2-RESEARCH.md) — public executive summary.
2. [`../SYSTEM-ARCHITECTURE.md`](../SYSTEM-ARCHITECTURE.md) — the authoritative
   correction to the old "bare-metal μITRON" shorthand, with the Linux /
   LIRO / ORIL / pthread evidence chain.
3. [`../CLAIMS.md`](../CLAIMS.md) — confidence boundaries and withdrawn
   extrapolations, including the A6300/R2 hardware-only AF claim.
4. [`docs/HANDOFF-主线进度与防幻觉-20261216.md`](docs/HANDOFF-主线进度与防幻觉-20261216.md)
   — detailed lab handoff. It contains the later correction that `mode=1`
   does not imply the long-exposure DDC branch.
5. [`docs/坏点校准调查-20261212.md`](docs/坏点校准调查-20261212.md) — initial
   calibration investigation and negative experiments.
6. [`docs/A7R2-ZIT逆向进展-20261215.md`](docs/A7R2-ZIT逆向进展-20261215.md)
   — static manager/bank analysis and real-code emulator results.
7. [`docs/索尼校准软件与ZIT服务证据.md`](docs/索尼校准软件与ZIT服务证据.md)
   — service command names, UIPC history and completed-callback findings.
8. The dated `GEMINI-回传-*.md` files — narrow independent analyses. The host
   later corrected parts of them; use the handoff as the final authority.
9. [`docs/idle-ZIT第二槽分支修正与离线候选-20261227.md`](docs/idle-ZIT第二槽分支修正与离线候选-20261227.md)
   — corrected `r2` branching and the unverified eight-byte candidate.
10. [`docs/PrintStructor-SWD恢复仓库-评估与下一步-20261227.md`](docs/PrintStructor-SWD恢复仓库-评估与下一步-20261227.md)
   — how to obtain the missing runtime evidence with SWD.
11. [`docs/firmware-platform/README.md`](docs/firmware-platform/README.md)
   — earlier update-container, updater, partition, diagnostic-light and
   flash-safety records, with historical status corrected inline.
12. [`docs/external-scan-20261229.md`](docs/external-scan-20261229.md)
    — newer public A7R2/A6000/A5100 projects and the critical CXD90014
    16×4 KiB LDEC constraint.

## Evidence labels

Historical notes use four levels:

- **measured**: directly observed on the camera or host, with logs/hashes;
- **static proof**: instruction/control-flow or real firmware emulator result;
- **hypothesis**: supported by multiple observations but not closed;
- **retracted**: disproved by a later clean experiment.

Old claims that “two hot pixels were removed”, “a coordinate mapping was
proven”, or “in-place logs prove cache failure” are retracted. Point counts
from different exposure/temperature conditions were contaminated by noise.

## Main conclusions

### Execution architecture

- The A7R2 is not a bare-metal μITRON camera. Its host is Linux 3.0.27 with
  `PREEMPT RT`. Sony's `liro.ko` kernel module supplies the actual
  μITRON-compatible task/synchronization/timing layer and carries tasks as
  Linux kernel threads.
- `liro.ko` reads and validates the ORIL v4 `av-cam.bin` image and enters its
  pre-entry and main entry. `av-cam.bin` is therefore a LIRO-hosted imaging
  image, not an ELF user process and not a raw standalone RTOS kernel.
- `im.elf` and libraries such as `libObj.so` are Linux user-space components.
  `libosal_utm.so` backs OSAL threads with pthreads; the matching kernel
  module uses kernel threads. User-side UIPC reaches the imaging/adjustment
  side through Sony's normal service boundary.
- The old "ARM + bare-metal μITRON" label in historical documents is
  retracted. See [`../SYSTEM-ARCHITECTURE.md`](../SYSTEM-ARCHITECTURE.md).

### Claim boundaries

- The earlier statement that A6300 focus superiority is entirely hardware and
  that no software is portable is withdrawn. File-size similarity and shared
  names do not establish identical implementations; see [`../CLAIMS.md`](../CLAIMS.md).
- Fixed bright clusters in PTP/JPEG live view and their reversible half-press
  change are measured. The proposed Prelight/DDC explanation and the proposed
  "automatic calibration" explanation for clean stills remain hypotheses.
- Public-search negatives, emulator/recovery guarantees, UIPC scope and SWD
  breakpoint feasibility are bounded in [`../CLAIMS.md`](../CLAIMS.md).

### Calibration and observations

- NAND replacement left this body without its original calibration/mapping.
  Normal photos invoke camera calibration and look clean; idle LV/high-ISO
  video show fixed points.
- The extreme-gain control had 39 persistent idle clusters. Stable half-press
  removed 36; release restored the idle set. Half-press is a discrete
  processing-state change, not just a global exposure change.
- `0x01320000` and `0x01320001` each have 15360 entries and cover the upper
  and lower full-frame halves. `0x01320004` has four internal segments and
  must not be globally sorted. Append/delete experiments did not establish a
  simple raw-coordinate mapping for idle LV.

### ZIT

- `ZIT_getDefectCorrectionData` (`0x43721d10`) has two direct callers:
  mode 0 feeds four output resources ending at
  `Acl::CAMHEAD_Z1C::setDefectPt`; mode 1 feeds two resources ending at
  `ImgDdcSetter::loadDefectPos`.
- For mode 1, original `r2 == 2` selects the long-exposure/DDC-specific
  construction; other values use the ordinary type-6 ZIT row path.
- `0x43ba6a24` selects `r2=2/1` from predicate `0x43718df8`;
  `0x43ba6a74` (used by Prelight) passes `r2=1`. “Prelight uses mode 1” is
  therefore not “Prelight uses the special long-exposure DDC branch”.
- `0x43b8d016` produces a 4×4 pointer/length matrix. `(6,6,6)` populates
  three columns in row 0; `(4,4,0)` populates two columns in all four rows.
  `0x43a66e78` packs rows into four buffers at `0x4000/6000/8000/a000`.
- Manager keys are version-like mode snapshots; counter `0x4410f9e6` can
  invalidate them. The managers are not reloaded on every unchanged call.

### DFE

The static path reaches:

```text
DfeCore::SetParam 0x4370d8a8
  -> resource dispatcher 0x43713640
  -> Img_imgSgc vtable slot 3 / SetMode 0x4370f3d5
  -> 0x4370f384 -> 0x43b8aef8
  -> 0xFC0B8000 / 0xFC0B9000 / 0xFC0BA000
```

The three sources are fields of `Camera::CamCore::SplitEESubController`.
Whether ordinary idle LV invokes this path, and with which mode/parameters,
is the key unresolved runtime question.

## Runtime direction

- [`../probes/uipc`](../probes/uipc) is the working direct-JNI route. Its v0.7
  probe returned real synchronized `G_CHK_CMP` and `G_CHK_ERR_PRM` replies.
- The `adjstctl.elf` + extracted-glibc “Adjust Probe” route is retired. The
  application sandbox cannot write external storage or `/cache`, and its
  private storage is below 1 MiB while extracted runtime files exceed 3 MiB.
  Revisiting that route is not useful.
- SWD is the strongest way to observe the exact runtime branch. The external
  PrintStructor project uses the same A7R2 model and documents CL1100/CL1101,
  RP2040 debugprobe wiring, live RAM reads and a non-flash updater recovery.
  Never connect the probe's 3.3 V/5 V supply to the camera.

## What is intentionally absent

No personal `Backup.bin`, calibration values, full/partition NAND dumps,
serial numbers, product codes, signing private keys, third-party service
manuals, source firmware images or packed flashable firmware are published.
The notes contain only the metadata and conclusions needed to reproduce the
analysis with a legally obtained copy of the firmware.

