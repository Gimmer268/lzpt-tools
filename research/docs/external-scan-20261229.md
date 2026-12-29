# External progress scan — 2026-12-29

This scan looked beyond the six originally monitored threads. GitHub repository
and issue searches for `ILCE-7RM2`, `A7R2 firmware`, and `CXD90014` found
several new, substantive projects. Reddit's unauthenticated search endpoint
returned HTTP 403 during this scan, so no Reddit conclusion is included.

## 1. Critical correction to this repository: LDEC page layout

[`highscrren-dotcom/cxd90014-a6000-mods`](https://github.com/highscrren-dotcom/cxd90014-a6000-mods)
(initial public release 2026-12-24) reports hardware-tested CXD90014 work and
an accompanying
[`Sony-PMCA-RE#778`](https://github.com/ma1co/Sony-PMCA-RE/issues/778):

- `nand.ko::muminlzp_request` computes `records = (1 << shift) >> 12`;
- for a 64 KiB page (`shift=16`) it passes 16 records to LDEC;
- stock `nflasha15` contains 16 independent 4096-byte substreams per page;
- a 4096-byte piece that does not compress uses raw `0x0F` fallback
  (4100 bytes encoded), giving a worst case of 129 512-byte sectors per page;
- compressing a whole 64 KiB page as one `0xF0` stream decoded in software but
  returned `-EIO` / boot-looped on hardware;
- the corrected A6000 packer recompresses changed ext2 pages as 16×4 KiB
  substreams and was hardware-tested.

**Impact on this repository:** `lzpt.py pack()` currently encodes one packed
`0xF0` stream for the full 64 KiB block. Its round-trip proof does not validate
the LDEC hardware record layout. Do not flash output from that path. The
in-place editor preserves original streams and does not introduce this error.
The packer needs a 16×4 KiB substream encoder, `0x0F` fallback per substream,
and worst-case sector validation before it can again be described as
hardware-valid.

The original hardware report was on A6000. A direct host audit subsequently
confirmed the same layout in all four target A7R2 stock containers, so this is
no longer only an inference from a sibling model.

### Host follow-up: the A7R2 stock containers confirm the same layout

Direct inspection of the A7R2 FW4.01 containers with
`tools/audit_substreams.py` found:

| image | pages | every page | decoded substreams | `0xF0` | `0x0F` | max encoded |
|---|---:|---:|---:|---:|---:|---:|
| `nflasha3` | 418 | 16×4096 B | 6688 | 6624 | 64 | 63488 |
| `nflasha7` | 99 | 16×4096 B | 1584 | 1542 | 42 | 64000 |
| `nflasha15` | 2727 | 16×4096 B | 43632 | 38417 | 5215 | 66048 |
| `nflasha16` | 2442 | 16×4096 B | 39072 | 36493 | 2579 | 66048 |

There were zero non-16×4096 pages and zero pages above 129 sectors. Thus the
hardware LDEC layout constraint is no longer merely inferred from A6000: it is
independently confirmed in the target A7R2 firmware. `lzpt.py pack()` is
definitely not hardware-compatible in its current form.

Other useful A6000 findings from the same project:

- CXD90014 Cortex-A5 has no hardware integer divide; patching with `udiv`
  causes `SIGILL`, so native mods must call a software divide helper;
- clearing the `WBI1` header in `nflasha5` forces cold boot after `/usr`
  patches instead of resuming a stale hibernation image;
- Flipper Zero SWD plus OpenOCD can halt Loader3 and force the USB updater
  without writing NAND;
- their custom firmware/boot results are for **A6000 3.21**, not A7R2.

## 2. A6000 full-system QEMU and ISP work

[`voxivoid/a6000-qemu`](https://github.com/voxivoid/a6000-qemu) provides QEMU
machine/device models for the CXD90014 A6000: Cortex-A5, NAND/LDEC, display,
input, USB virtual cable, PowerVR/DMP graphics and an interactive camera-body
UI. The README reports booting unmodified official A6000 3.21 and documents
peripheral tests. The repository also includes:

- an A6000 ISP register map and live dumps;
- experiments to alter Creative Style/look parameters in RAM/ISP registers;
- tools for kernel logs, RAM browsing and a guest shell;
- explicit warnings that the reference hardware notes grew from platform
  analysis and are not all A6000-verified.

This is the most substantial public full-system emulator for this SoC family.
No A7R2 machine exists in the repository. It could accelerate an A7R2 port by
reusing CXD90014 CPU/NAND/display models, but A7R2 sensor/readout, firmware
addresses, WBI and DFE/DDC paths still require model-specific work.

Follow-up on 2026-12-30 also confirmed
[`Kagander/a6k-emulator`](https://github.com/Kagander/a6k-emulator), an Apple
Silicon branch built from `voxivoid/a6000-qemu`. Its README reports unmodified
A6000 3.21 reaching shooting menus, simulated live view, 6000×4000 JPEG/ARW
capture, continuous shooting, playback, Android apps, a root shell and GDB.
Movie recording, lens, real sensor, Wi-Fi and NFC remain unmodeled. This is
again A6000-only, but it is a much more complete execution environment than a
few function harnesses.

The small emulators in this repository (`zit_output_matrix_emu.py` and
`zit_row_pack_emu.py`) are function-level checks, not full camera emulators.

## 3. A5100 mainline Linux running in RAM

[`kurtmc/a5100-mainline-linux`](https://github.com/kurtmc/a5100-mainline-linux)
reports Linux 7.4 running on an ILCE-5100, firmware 3.10, on the same
CXD90014 family. The README claims hardware-verified:

- boot from Sony's running system in about 38 seconds;
- 640×480 display at 50 frames/s;
- USB console/file transfer, buttons and Wi-Fi;
- IMX210 live view and full-size 6000×4000 photos using register sequences
  recorded from Sony software;
- SD/exFAT save and Android 13/LineageOS 20 experiments;
- no focus or mechanical shutter yet and a minimum exposure around 1/72 s.

The kernel and takeover live in RAM; removing the battery restores Sony
software. It is an A5100 port, not tested on A7R2, whose sensor and platform
configuration differ. It proves that a non-Sony OS can operate much of this
SoC family and supplies reusable display/USB/timer/analog-input knowledge.

## 4. Two new A7R2 static-research repositories

### `yuerangao66-debug/A7R2-CFW`

Published 2026-12-29, this is a small reproducible offline repository with
Python parsers and tests. It studies how opening a camera app changes the
Scalar/stock path:

- parses UXC/XDB resources and reports a shared UI string namespace;
- traces SteadyShot setter/observer requests;
- compares default, stock stills, mixed stills and Scalar stills model paths;
- finds common `ModelStillRecToInstance` factory use while stock and Scalar
  select different tree controllers.

Despite the repository name it contains no firmware binary, no flashable
image and no device validation. It does not address defects or DDC.

### `jjingith/a7r2-firmware-research`

Published 2026-12-18 as an evidence-oriented research atlas. The public
snapshot consists of reports, not executable source, while address-level
evidence remains in a private workspace. Its useful claims/leads are:

- menu database, UXC string format and same-length reversible offline edits;
- generic menu handler dispatch and a menu→`ModelExecute`→model-plugin path;
- several AF/AELW consumers live in external `model*.so` files absent from its
  approved corpus;
- BackupManager write APIs are inside the corpus, with read/restore/default
  lifecycle still its proposed next milestone;
- no bootable modified firmware or device-validated feature change.

Because public code/evidence is limited and the snapshot has only two commits,
treat its mappings as leads to reproduce, not independently verified facts.

## 5. Other ecosystem signals

- [`Ueky2000/sony-a7r-cfw`](https://github.com/Ueky2000/sony-a7r-cfw) reports
  a hardware-verified **first-generation ILCE-7R** (not A7R2) custom firmware
  v3.36 based on official 3.20. It injects native interval shooting, minimum
  shutter speed, extended/BULB shutter modes and playback controls through
  UXC/native libraries plus two in-place `av-cam.bin` TPZL blocks. This proves
  substantial native CFW on the older CXD90014 A7R, but model addresses,
  sensor, settings and boot layout cannot be transplanted to A7R2.

- [`zxx1201/recipe-lab-cn-mod`](https://github.com/zxx1201/recipe-lab-cn-mod)
  is a heavily modified A7R2 PMCA app for key layout, playback and hardware
  aperture/shutter exposure control. It is application-layer UI/control, not
  firmware/calibration modification.
- [`masterflai/pmca-re-reloaded`](https://github.com/masterflai/pmca-re-reloaded)
  is a Rust cross-platform successor for apps/settings/backups/firmware
  packaging. It may improve tooling but is not A7R2-specific research.
- [`wiliamzhou07/sony-alpha-fw-research`](https://github.com/wiliamzhou07/sony-alpha-fw-research)
  is a detailed α1/α1 II AI-AF study, but those cameras use CXD90057/58,
  not CXD90014. It is methodological context, not an A7R2 AI-AF port.
- `Sony-PMCA-RE#775` is another XML-launcher-icon boot-loop on NEX-6
  (older CXD4132). It reinforces the mandatory PNG launcher rule; CXD90014
  SWD addresses do not apply to that body.

## 6. What this changes for our work

1. **Immediate:** quarantine `lzpt.py pack()` from hardware use. Keep
   in-place stream-preserving edits separate and safe.
2. **A7R2 runtime:** SWD remains the strongest next step; none of the new
   repositories provides an A7R2 runtime trace for `SetMode/SetParam/ZIT`.
3. **Hot pixels:** no new public A7R2 defect-table or DDC calibration solution
   appeared in repository/issue search. Our 39/36/34 observation and
   `r2`/DFE correction remain the most specific public work found.
4. **Emulation:** an A6000 full-system QEMU now exists. Porting it to A7R2 is
   a much larger but now more plausible path than writing an emulator from
   zero; function-level Unicorn scripts here remain only targeted tests.
5. **Custom firmware:** modified firmware boots are demonstrated for A6000,
   not A7R2. Do not transfer bootability, addresses or safety conclusions to
   A7R2.

