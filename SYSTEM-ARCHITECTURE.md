# ILCE-7RM2 system architecture: Linux-hosted LIRO

Last verified: 2026-12-30.

This note corrects the earlier shorthand that described the imaging side as a
bare-metal "ARM + μITRON" system. That description was wrong: the A7R2 runs a
Linux real-time kernel and a Sony μITRON-compatible task layer inside a Linux
kernel module.

The evidence below comes from the stock ILCE-7RM2 firmware 4.01 image set. No
device-specific calibration data, NAND dump or private log is included.

## Conclusion

```text
CMOS / DFE / DMA / interrupts / Vsync
                    |
                    v
Linux 3.0.27_nl-rt106, ARM SMP PREEMPT_RT
|
|-- kernel space
|   |-- liro.ko
|   |   |-- μITRON-compatible task, semaphore, mailbox, event,
|   |   |   alarm and cyclic-handler layer
|   |   |-- tasks carried by Linux kernel threads and real-time scheduling
|   |   `-- av-cam.bin (ORIL v4 loadable imaging image)
|   |       focus, metering, live view, defect correction and image pipeline
|   |
|   |-- osal_utm.ko / osal_uipc.ko and hardware drivers
|   `-- kernel-side UIPC messaging
|
`-- user space
    |-- im.elf, libObj.so, menus and media services
    |-- libosal_utm.so -> pthreads
    `-- user-side UIPC messaging
```

The accurate name is therefore **Linux PREEMPT_RT with a Sony
μITRON-compatible task layer (LIRO), whose tasks run as real-time Linux kernel
threads**. It is neither a standalone bare-metal RTOS nor a pure user-space
Unix implementation.

## Evidence chain

### Linux is the host kernel

`vmlinux.bin` from the imaging partition contains:

```text
Linux version 3.0.27_nl-rt106 ... #1 SMP PREEMPT RT
Wed Feb 18 17:59:53 JST 2015
```

It also contains the expected real-time scheduling pieces (`CONFIG_PREEMPT_RT`,
`sched_rt.c`, high-resolution timers and `isolcpus=` support). The kernel
banner is also visible in the user-facing Android image, so this is not an
artifact of one unpacker.

### `av-cam.bin` is not a standalone ELF process

`av-cam.bin` is an ORIL v4 image. Its first word branches to an ORIL entry, and
its header contains an `ORIL` magic and a table of entry, lifecycle and helper
addresses. It is not an ELF executable and has no standard ELF interpreter.

The image used for the address-level research in this repository has SHA-256:

```text
a7ba80fca928a77c47d6b99c8f64660992d9f59f4a0852ead1d715aaa1e8b417
```

### LIRO loads and owns the imaging image

The IMDB table in `libIMDB.so` includes `/usr/kmod/liro.ko`. `im.elf` constructs
the matching module arguments, including:

```text
fn=/system/av-cam.bin load=1 debug=1
```

and enters the Linux module path. `liro.ko` reports:

```text
author=Sony Corporation
license=Proprietary
vermagic=3.0.27_nl-rt106 SMP preempt mod_unload ARMv7
```

Its module parameters include `fn`, `load`, `debug`, `delay` and `adr`.
Its loader opens the image, reads it in 4096-byte chunks, checks the `ORIL`
magic and version 4, then calls the image's pre-entry and main entry.

### LIRO is a μITRON-compatible layer, not just legacy naming

`liro.ko` contains real implementations of `cre_tsk`, `acre_tsk`, `act_tsk`,
`sta_tsk`, `ext_tsk`, `wup_tsk`, `slp_tsk`, `dly_tsk`, `chg_pri`, `rot_rdq`,
the semaphore/mailbox/event/flag APIs, alarms and cyclic handlers.

It supplies a task control block, task states, priority queues, wait objects,
periodic handlers and scheduling hooks. This is substantive RTOS behavior,
not merely a collection of diagnostic strings.

### The LIRO task carrier is Linux, not a second bare-metal scheduler

The observable implementation uses Linux kernel facilities:

- `os_create_task` creates a `kernel_thread`;
- `os_thread_bind` calls `kthread_bind`;
- `tsk_thread_helper` uses `schedule()` and `wake_up_process()`;
- `dly_tsk` calls the hardware-timer interface and then yields through the
  scheduling hooks;
- `os_tsk_setprio` converts the μITRON priority and enters Linux
  `sched_setscheduler` with policy 1 (`SCHED_FIFO`).

Thus Linux decides when a runnable kernel thread runs. LIRO supplies the
μITRON task semantics, priority model, synchronization objects and periodic
services around those Linux threads.

### User space uses the same OSAL names with a pthread backend

`im.elf` is a normal ARM Linux dynamically linked executable. It uses
`/lib/ld-linux.so.3`, glibc, pthreads, `dlopen` and OSAL shared libraries.

The user-space `libosal_utm.so` implements `osal_create_waitable_thread` with
`pthread_create`, `pthread_mutex_*`, `pthread_join` and `pthread_exit`. Its
thread trampoline sets a thread name and uses `sched_setscheduler`; the
configured real-time cases use `SCHED_RR`. `osal_set_cpu` calls
`sched_setaffinity`.

The kernel-side `osal_utm.ko` has the corresponding kernel-thread backend.
The matching `.so` and `.ko` names are different backends for the same OSAL
interface, not evidence of one mode of execution.

User-side libraries use UIPC to send commands to the imaging/adjustment side.
This is why a user-space JNI probe can communicate with the normal adjustment
service, while a user-space call to an `av-cam` internal function is not a
valid entry point.

## Consequences for analysis and modification

1. Treat `libObj.so` and `av-cam.bin` as different execution worlds. User-side
   GOT, menu or pthread hooks do not automatically change the LIRO tasks.
2. Treat `av-cam.bin`/`liro.ko` changes as kernel-level, real-time changes.
   A bad address, priority, cyclic handler or state transition can panic the
   kernel or disturb the frame pipeline rather than merely restart an app.
3. UIPC is the normal, observable bridge for calibration and runtime inquiry.
   Runtime work should begin with bounded read-only messages.
4. A useful emulator can host the LIRO API layer on a normal Linux process and
   execute the original av-cam image while stubbing hardware time. It does not
   need a source-level reconstruction of every instruction. Accurate Vsync,
   DMA, register and interrupt models remain the hard part.
5. Focus/AI changes must either replace or wrap functions inside the LIRO-hosted
   imaging workload, or run beside it and return results over a bounded shared
   path. They also have to respect the real-time frame budget.

## Still unproven

This correction fixes the execution architecture, not every detail inside it:

- the complete LIRO task table and CPU affinity map for imaging;
- which av-cam functions are invoked on each idle live-view frame;
- the exact DFE/DDC defect path used during idle versus half-press;
- how much of the imaging cadence comes from LIRO cyclic/alarm handlers versus
  av-cam's own state-machine and Vsync logic;
- virtual-address-to-physical translation for low-interference SWD RAM reads
  and runtime breakpoints.

Those questions must be settled by targeted runtime observation. The earlier
bad-pixel measurements and static addresses remain valid; only the
"bare-metal μITRON" architectural label is retracted.
