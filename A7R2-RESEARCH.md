# ILCE-7RM2 (α7R II) research status

Last reviewed: 2026-12-30.

This is a public, deliberately sanitized status report from an ongoing
ILCE-7RM2 / CXD90014 investigation. It is not a flashing guide. Raw calibration
data, device-specific memory dumps, serial numbers and private logs are not
included.

Claims that are frequently overextended are tracked separately in
[`CLAIMS.md`](CLAIMS.md). That register includes withdrawn conclusions from
earlier notes.

## Status at a glance

| Area | Status | Evidence |
|---|---|---|
| LZPT decode / in-place edit | implemented and software-verified | `lzpt.py unpack/check`, `lzpt_inplace.py`, `VERIFICATION.md` |
| LZPT full recompression | **quarantined for flashing** | software round-trip passes, but current monolithic stream layout conflicts with the 16×4 KiB layout confirmed in all four A7R2 stock containers; see `research/docs/external-scan-20261229.md` and `tools/audit_substreams.py` |
| Normal-system adjustment IPC | working | JNI UIPC probe received synchronized `G_CHK_CMP` / `G_CHK_ERR_PRM` replies on the camera |
| System architecture | corrected 2026-12-30 | Stock FW 4.01 evidence shows Linux 3.0.27 PREEMPT_RT, a μITRON-compatible `liro.ko` task layer carried by kernel threads, and an ORIL v4 `av-cam.bin`; see [`SYSTEM-ARCHITECTURE.md`](SYSTEM-ARCHITECTURE.md) |
| Fixed hot pixels in idle live view | reproduced and narrowed | 39 persistent hot clusters at extreme gain; 36 disappear during stable half-press and return after release |
| Exact idle defect table / data path | open | static call graph narrowed; runtime call not yet observed |
| Firmware recovery | demonstrated | normal operation restored after repair; independent A7R2 SWD recovery is public |
| SWD runtime observability | proven on the same model by an external project; not yet used for this defect investigation | [PrintStructor/sony-cxd90014-swd-recovery](https://github.com/PrintStructor/sony-cxd90014-swd-recovery) |

## System architecture: correction to an earlier shorthand

The imaging side is **not** a standalone bare-metal "ARM + μITRON" system.
The A7R2 runs Linux 3.0.27 with `PREEMPT RT`; Sony's `liro.ko` kernel module
then supplies a μITRON-compatible task layer whose tasks are carried by
real-time Linux kernel threads. `liro.ko` reads and enters the ORIL v4
`av-cam.bin` imaging image.

User-space services are a second world: `im.elf` and libraries such as
`libObj.so` use Linux glibc/pthreads and UIPC. The user-space
`libosal_utm.so` backs OSAL threads with pthreads, while the kernel-side
`osal_utm.ko` uses kernel threads.

This is a hybrid architecture:

```text
Linux PREEMPT_RT
  + LIRO μITRON-compatible task layer (kernel module)
  + av-cam.bin ORIL v4
  + user-space OSAL/pthreads and UIPC
```

It is neither a bare-metal RTOS nor a pure user-space Unix implementation.
The complete evidence chain, binary facts and consequences for emulation and
modification are in [`SYSTEM-ARCHITECTURE.md`](SYSTEM-ARCHITECTURE.md).
Earlier documents that still say "ARM bare-metal μITRON" are historical and
are superseded by that note.

## The calibration problem

One repaired ILCE-7RM2 had its NAND replaced. The camera returned to normal
operation, but device-specific calibration/mapping information was lost.

Observed behaviour:

- ordinary high-ISO still photographs are observed clean; automatic
  calibration is a proposed explanation, not a proved cause;
- idle high-ISO live view and video show fixed bright pixels;
- the visible set changes gradually with ISO, but half-press is a discrete
  switch to a different defect-processing state;
- in the extreme-gain dark-field experiment, all nine historically tracked
  positions were present. Across the wider image there were 39 persistent
  clusters;
- stable half-press removed 36 of those 39, and release restored the original
  set at the same coordinates.

The result is not explained by a simple global exposure change. Half-press
switches the output pipeline or readout into another reversible state. Calling
that state "Prelight/DDC correction missing from idle" is the leading
hypothesis; gain/readout mode, DFE mode, display processing and table selection
have not yet been separated.

## Sony extended-property snapshots

Three read-only `Sony GetAllExtDevicePropInfo` snapshots were decoded. The
decoder handles the `u32 count`, `u32 reserved`, variable-length Sony DPD
record format (37 records on this body).

Findings:

- the first snapshot was taken after PTP inactivity; many exposure/readout
  fields still contained zero;
- the first half-press initialized those fields. Comparing it directly with
  the inactive snapshot mixes wake-up with focus/prelight state;
- between stable half-press and release, only `0xD20D ShutterSpeed` and
  `0xD213 FocusFound` changed among the decoded values;
- `0xD221 LiveViewStatus` stayed at 1 after release even though the hot-pixel
  set returned.

No public PTP property exposed the active defect-correction table or the DDC
state. Polling ordinary Sony properties therefore cannot identify or force the
correction state.

## ZIT defect loader: static findings

The following addresses refer to ILCE-7RM2 `av-cam.bin`, linked at
`0x43541000` (the image used during this work had SHA-256
`a7ba80fca928a77c47d6b99c8f64660992d9f59f4a0852ead1d715aaa1e8b417`).

`ZIT_getDefectCorrectionData` at `0x43721d10` has two direct callers for its
two output-resource chains:

- mode 0: `0x43ba6898`, followed by the four-slot manager
  `0x43ba6ca2` and `Acl::CAMHEAD_Z1C::setDefectPt`;
- mode 1: `0x43ba69e0`, followed by the two-slot manager
  `0x43bc8082` and `ImgDdcSetter::loadDefectPos`.

The mode-1 branch is more specific than its old shorthand suggested:

- original `r2 == 2` enters the long-exposure/DDC-specific construction;
- other `r2` values enter the ordinary type-6 ZIT row path;
- wrapper `0x43ba6a24` selects `r2 = 2` when predicate `0x43718df8`
  returns zero, otherwise `r2 = 1`;
- wrapper `0x43ba6a74`, used by Prelight, passes `r2 = 1`.

Consequently, “Prelight calls mode 1” does **not** mean that Prelight uses the
special long-exposure DDC branch. Its direct call enters the ordinary ZIT path.

The function containing `0x43881c00/18` begins at `0x43881694`; its nearby
logging identifies `ReadExecuteBase`, `Stage_ReadExecute`,
`Stage_DfeRawTrans`, `Stage_Branch_LoadLongExpDefCorData` and Bulb logic.
That chain is part of still-read execution, not a proven idle preview loop.

### An unverified local control-flow candidate

In wrapper `0x43ba6a24`, eight bytes at VA `0x43ba6a34` / file offset
`0x665a34` select the second-pass input:

```text
original:  00 28 14 bf 01 26 02 26
candidate: 01 26 00 bf 00 bf 00 bf
```

An offline Unicorn test confirmed the intended change: with the predicate
returning zero, the original passes `r2=2` and the candidate passes `r2=1`.
No on-camera result exists for this edit. It could change DDC/long-exposure
behaviour or feed an incompatible format to idle. Treat it as a research
hypothesis, not a patch.

## DFE path reached by static analysis

The image-SGC and DFE layers were followed upward and downward:

```text
high-level imaging configuration
  -> 0x437fd3ac -> 0x43bbeaf4
  -> DfeCore::SetParam at 0x4370d8a8
  -> resource dispatcher at 0x43713640
  -> Img_imgSgc vtable slot 3: 0x4370f3d5 (SetMode)
  -> 0x4370f384 -> 0x43b8aef8 dword copy
  -> 0xFC0B8000 / 0xFC0B9000 / 0xFC0BA000
```

`0x43713640` walks 11 DFE resource objects and calls matching virtual
operations. `SetMode` obtains three source pointers from an inner object at
`+0x54/+0x58/+0x5c`; mode-dependent checks log when a required DDC parameter
is null.

RTTI identifies the inner object as
`Camera::CamCore::SplitEESubController` (typeinfo `0x441b8dfc`, vtable
address point `0x44197200`). The three source fields point into that
controller's work buffers. This tie to split/long exposure means the three
hardware upload addresses must not be assumed to be the ordinary idle LV
defect table without runtime confirmation.

The current question is therefore precise:

1. Does idle live view invoke `DfeCore::SetParam` / `Img_imgSgc::SetMode`?
2. If yes, which mode is passed and which of the three DDC source buffers is
   consumed?
3. If no, which separate preview/DFE state produces idle output and why does
   half-press change it?

## Runtime tooling: use the UIPC probe, not the glibc wrapper

Two approaches were tested for sending adjustment-service messages from the
camera-side app sandbox.

### Dead end: `adjstctl.elf` plus copied glibc

The camera app UID cannot write its external card or `/cache`; its private
directory has less than 1 MiB available. Extracted glibc plus `adjstctl.elf`
needs about 3 MiB. The older “Adjust Probe” therefore repeatedly failed before
starting `adjstctl`, with `no writable directory` or `ENOSPC`. Revisiting this
route with more directory names does not change the sandbox limit. Do not use
it as the runtime bridge.

### Working approach: direct OSAL JNI UIPC

`A7R2-UIPC-Probe` loads `/system/lib/libosal_uipc.so`, allocates an OSAL
message and calls `osal_snd_sync_msg(0x000301d7, message)`. On the camera it
successfully returned synchronized buffers for:

```text
G_CHK_CMP      block 0x0404, code 0x0001
G_CHK_ERR_PRM  block 0x0404, code 0x0002
```

This avoids extracted libraries and filesystem writes.

The existing v0.7 probe sends a fixed `0x140`-byte request without payload.
`S_ADJ_BLOG_START 0x0490/0x4006` and `STOP 0x0490/0x4007` look compatible
with that path, but `READ 0x0490/0x4008` may return a larger buffer and must
not be guessed. The next offline task is to recover the request/response
layout from `adjstctl.elf`'s `--obfile` path before adding it to JNI.

## SWD and recovery

The independent project
[PrintStructor/sony-cxd90014-swd-recovery](https://github.com/PrintStructor/sony-cxd90014-swd-recovery)
documents the same ILCE-7RM2, SY-1058 board and FW 4.01:

- `CL1100 = SWCLK`, `CL1101 = SWDIO`; use an RP2040 debugprobe with 100 Ω
  series resistors and common GND;
- the IO domain is 3.15 V; do not connect the probe's 3.3 V/5 V supply;
- DPIDR is `0x3ba02477`, four Cortex-A5 cores;
- the project reads kernel/Android RAM logs while the camera runs;
- it also forces the in-RAM Loader3 updater check without writing flash, then
  removes a boot-looping app with PMCA `updatershell`.

This is the strongest route to the missing runtime evidence. The candidate
observation points include `0x4370d8a8`, `0x43713640`, `0x4370f3d5` and
`0x43721d10`, compared across idle, half-press and release. Those addresses
are `av-cam` virtual addresses; direct AHB reads of physical RAM require
page-table translation, while CPU instruction breakpoints can use virtual
addresses after the MMU.

Runtime breakpoints are more invasive than they look: these functions execute
in a real-time kernel/thread context. Halting a CPU can miss Vsync/frame
deadlines, stall a driver lock or watchdog, or interrupt an in-flight storage
write. Start with bounded read-only messages and non-halting observations;
only then use one narrowly scoped breakpoint at a time.

SWD probing can damage hardware through shorts or mechanical contact. The
external project's verified recovery path and read-back checks should be
followed before introducing any temporary instruction breakpoint.

## Confirmed negative results / retired hypotheses

- Pre-AF and focus-mode changes do not remove the idle hot pixels. Pre-AF is
  not a way to keep the Prelight defect state active.
- No ordinary Sony PTP property was found that identifies or controls the
  active defect table.
- Writing additional raw candidate coordinates into the investigated static
  properties did not eliminate the nine tracked idle points. This does not
  prove that every possible row/format is irrelevant.
- `A_LV_DATA 0x0404/0x0040` falls through an asynchronous FSM lookup and is not
  a convenient direct live-view handler.
- The service command name `A_ZIT_LV` alone does not prove that idle display
  calls it.
- The `adjstctl`/glibc file-runtime probe route is closed by the camera
  sandbox; the JNI UIPC route supersedes it.

## Next evidence to collect

1. Use the working UIPC JNI to recover BLOG request/response details offline,
   then capture one bounded idle/half-press/release run if READ is viable.
2. Prefer SWD breakpoints or a translated-memory snapshot at
   `DfeCore::SetParam`, `Img_imgSgc::SetMode` and
   `ZIT_getDefectCorrectionData`; record which path idle actually executes.
3. Only after that observation, decide whether the correct repair is restoring
   a calibration row/format or keeping the DFE/DDC state active during idle.
4. Do not flash the eight-byte candidate or publish device-specific mapping
   dumps as a shortcut.

## Related references

- [PMCA](https://github.com/ma1co/Sony-PMCA-RE) and `fwtool.py`
- [PrintStructor/sony-cxd90014-swd-recovery](https://github.com/PrintStructor/sony-cxd90014-swd-recovery)
- `INVARIANTS.md`, `SERIAL.md` and `VERIFICATION.md` in this repository for
  the independently scoped LZPT and MULTI-terminal findings

