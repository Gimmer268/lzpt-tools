# Claim confidence register

Last reviewed: 2026-12-30.

This register records conclusions that are especially easy to overstate. Its
purpose is to keep four different things separate:

1. what was observed;
2. the mechanism proposed to explain it;
3. the scope in which it was tested;
4. what action is justified.

A statement is not promoted from "hypothesis" to "confirmed" merely because it
is plausible or repeatedly quoted in older notes.

## Current claims

| Claim | Status | What the evidence establishes | What it does not establish |
|---|---|---|---|
| A7R2 execution architecture | **Confirmed; corrected 2026-12-30** | Stock FW 4.01 contains Linux 3.0.27 `PREEMPT RT`; `liro.ko` supplies the μITRON-compatible task layer and loads/enters ORIL v4 `av-cam.bin`; user-space OSAL uses pthread/UIPC | Complete task-to-CPU map and the exact per-frame imaging path |
| LZPT decode/edit and 16×4 KiB layout | **Confirmed structure; quarantine justified** | Four A7R2 stock containers contain 5,686/5,686 pages with 16 decoded 4096-byte substreams; independent A6000 hardware work reports the monolithic-stream failure mode | A direct A7R2 boot failure for the current monolithic `pack()` output has not been performed; it must not be performed merely to fill that evidence gap |
| Idle live-view fixed bright clusters | **Measured** | At extreme gain the PTP/JPEG live-view output had 39 persistent clusters; stable half-press removed 36; release restored 34 within ≤0.5 px | These are not sensor RAW measurements; JPEG/display processing is already in the observation |
| Why half-press removes the clusters | **Hypothesis** | The switch is discrete and reversible and is consistent with a Prelight/DFE/DDC state change | It is not proven that idle "fails to retain Prelight", nor that one ZIT table alone causes the change; gain/readout, DFE mode, display processing and different tables remain live alternatives |
| Why still photographs look clean | **Observation + hypothesis** | Still captures were observed clean | "The camera automatically calibrates" is a proposed mechanism; dark-frame subtraction, different readout, exposure timing, gain path and other processing were not separated |
| A6300 focus advantage is entirely hardware | **Withdrawn as a conclusion; hypothesis only** | A6300 is later, has different AF coverage and resolution; the two FW images are highly similar in size and share many names and strings | Same function/type names do not prove identical instructions or thresholds; `idt_cam.bin`, `bonobo.bin`, `vmlinux.bin`, other libraries, board timing, bandwidth, lens and scheduling were not ruled out. "No software is portable" is unsupported |
| R2/R3 gap is caused only by a hardware front-end LSI | **Unproven hypothesis** | Same or nominally similar CMOS/processor markings and different delivered performance | Chip markings do not isolate clock, memory bandwidth, board peripherals, AF sensor/lens, firmware algorithms, scheduling or calibration; a system-level comparison is required |
| Absence of a direct `BL` means the function is unused | **Invalid inference** | A static scan can enumerate direct branches that it recognizes | Vtables, callbacks, function-pointer tables, bytecode dispatch, thunks and custom image relocations can hide callers. Say only "no direct call was found in this scan" |
| RTTI/log names mean the image is unstripped | **Overstatement** | Thousands of RTTI type names, methods in logs/types and source filenames remain | There is no complete function symbol table or debug type information; names are anchors, not a full source map |
| No public A7R2 emulator/CfW was found | **Time- and scope-limited absence** | No publicly indexed, independently verifiable A7R2 full-system emulator or modified-boot report was found as of the scan date | A private emulator or unreleased modification may exist. A claimed emulator must be checked for whether it covers UI/Linux only, the LIRO tasks, or DFE/CMOS/register timing |
| An emulator and recovery chain make experiments reversible | **Too broad** | Emulation and SWD/update recovery materially improve recoverability | Analog faults, NAND/ECC defects, power loss, hidden persistent state, WBI reload, unmapped partitions and unmodelled hardware can still defeat recovery. Firmware work remains a risk-bearing action |
| UIPC is accessible from a normal camera app | **Confirmed for tested scope** | JNI probe sent two read-only adjustment-service requests and received synchronized replies | It does not prove arbitrary handlers, payload sizes, permissions or write commands are safe or available |
| A library references `/dev/mem` | **Capability in that library** | Binary analysis shows the code path | It does not prove the camera-app UID can open it; runtime permission must be tested read-only |
| SWD can stop at `av-cam` virtual addresses | **Plausible, not demonstrated on this workload; high risk** | External A7R2 work reads known physical RAM and changes Loader3 state; ARM debug logic can use virtual addresses when the right context/core is selected | LIRO tasks are real-time kernel threads and may run on any of four cores. VA→PA, ASID/core selection, task migration, SMP halt behavior and watchdog/storage effects remain unresolved. Prefer non-halting traces and bounded reads |
| A7R2 modified firmware has publicly booted | **No verified public report found as of 2026-12-30** | Public evidence reviewed so far showed other models and an external same-model SWD recovery project | Absence from an index is not proof that no private or unindexed project exists |

## Promotion rules

- A **string, class name or function name** is an anchor, not proof of an
  implementation or runtime path.
- A **single-file comparison** cannot establish a whole-system hardware or
  software cause.
- "Only direct callers" is a statement about a static scan, not about runtime
  exclusivity.
- A **public-search negative** must include a date and sources searched.
- An **output observation** (JPEG, PTP, display) must say which processing
  boundary produced it.
- A **safe action restriction** may remain in force even when direct evidence
  is incomplete; for example, LZPT `pack()` remains flashed-blocked despite
  the lack of an intentional A7R2 boot-failure experiment.
- Before changing a hypothesis to a confirmed mechanism, name the observation
  that would falsify it and collect that observation.

## Immediate research consequences

1. Retain the LZPT flashing quarantine.
2. Retain the measured idle/half-press/release bright-cluster result, but
   describe its cause as open.
3. Do not repeat the A6300/R2 "hardware-only, nothing to port" conclusion.
4. Treat Prelight/DDC as the leading fixed-pixel hypothesis, not the answer,
   until runtime hit or state evidence closes it.
5. Treat private A7R2 emulator reports as unassessed artifacts until their
   coverage and hardware fidelity are inspectable.
