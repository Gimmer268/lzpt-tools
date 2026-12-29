# 指令级证据：`uc_mkfs.elf` 的格式化范围 与 `init` 的 shell

本文只放"可复现的硬证据"，配合 `刷写安全审计与留后手-20260926.md` 阅读。
所有地址都是 ELF 虚拟地址（Thumb），工具是 `work/mkfs_dis.py` / `work/callers.py` /
`work/init_probe.py`（capstone 反汇编，非人工猜测）。

---

## 1. `uc_mkfs.elf`（6,080 字节，ARM Thumb）

路径：`work/a7r2fw/unpacked/updater.img_unpacked/bin/uc_mkfs.elf`

### 1.1 `.rodata` 字符串与地址

```
00008c14  'ExecuteMkDosfs'
00008c23  'full'
00008c28  '[DETAIL][MKFS]Format mode "full"'
00008c49  'app'
00008c4d  '[DETAIL][MKFS]Format mode "app"'
00008c6d  '[ERROR][MKFS][Invalid Format mode -m %s'
00008c95  '[ERROR][MKFS] Invaid command parameter %c'
00008cbf  'm:f:'
00008cc4  'Usage : uc_mkfs [-m mode] -f filename'
00008cea  '        mode : "full" --> full format'
00008d10  '               "app"  --> without backupdata, updater flag'
00008d4b  '        filename : mount.conf'
00008d69  '/dev/nflasha1'
00008d77  '/dev/nflasha2'
00008d85  'mkdosfs -f 1 -s %lu %s'
00008e4f  'vfat'
00008e54  'prfile'
00008e5b  'none'
```

literal pool（供下面的 ldr 使用）：

```
0x87c8 = 0x00011200   ; optarg 全局
0x87cc = 0x00008c23   ; "full"
0x87d4 = 0x00051388   ; 模式标志全局
0x87d8 = 0x00008c49   ; "app"
0x87e4 = 0x0005138c   ; filename 全局
0x8864 = 0x00008d69   ; "/dev/nflasha1"
0x8868 = 0x00008d77   ; "/dev/nflasha2"
0x8934 = 0x00040180   ; 表长度
0x8938 = 0x00011208   ; mount.conf 解析结果表
```

### 1.2 `-m` 的取值映射（位于 getopt 循环 `0x8744`-`0x87c4`）

```
0x8754  cmp      r1, #0x6d                ; 'm'
0x8758  ldr      r3, [pc,#0x6c]           ; optarg
0x875a  ldr      r0, [pc,#0x70]           ; "full"
0x8760  blx      strcmp
0x8766  cbnz     r0, #0x8776
0x876e  ldr      r3, [pc,#0x64]           ; = 0x51388
0x8770  str.w    r8, [r3]                 ; mode = 0   <-- "full"
...
0x8776  ldr      r0, [pc,#0x60]           ; "app"
0x877a  blx      strcmp
0x877e  cbnz     r0, #0x878c              ; 其它 -> 报错
0x8786  movs     r2, #1
0x878a  str      r2, [r3]                 ; mode = 1   <-- "app"
```

结论：**`-m full` → 标志 0；`-m app` → 标志 1**。

### 1.3 判断"这一条要不要格式化"（`0x8820`，参数 r0=标志，r1=表项）

```
0x8820  add.w    r3, r1, #0x2000
0x8826  mov      r5, r0                   ; r5 = 模式标志
0x8828  ldr      r3, [r3]                 ; 表项 +0x2000 = 类型
0x882c  mov      r4, r1                   ; r4 = 表项(开头就是设备名字符串)
0x882e  cmp      r3, #1                   ; 只有 vfat(1) 才处理
0x8830  bne      #0x885e                  ; 否则 return 0
0x8832  ldr      r0, [pc,#0x30]           ; "/dev/nflasha1"
0x8834  blx      strcmp
0x8838  cbz      r0, #0x8860              ; == nflasha1 -> return 0（永不格式化）
0x883a  cbnz     r5, #0x884c
; --- 标志 == 0（full） ---
0x883c  ldr      r0, [pc,#0x28]           ; "/dev/nflasha2"
0x8840  blx      strcmp
0x8844  subs     r0, #0
0x8846  it ne / movne r0, #1
0x884a  pop      {r4,r5,r7,pc}            ; return (dev != nflasha2)
; --- 标志 != 0（app） ---
0x884c  ldr      r0, [pc,#0x18]           ; "/dev/nflasha2"
0x8850  blx      strcmp
0x8854  rsbs.w   r0, r0, #1
0x8858  it lo / movlo r0, #0
0x885c  pop      {r4,r5,r7,pc}            ; return (dev == nflasha2)
0x885e  movs     r0, #0  ; pop            ; 类型不是 vfat
0x8860  movs     r0, #0  ; pop            ; 设备是 nflasha1
```

即：
- 传进去的标志 = `1` → 只有 `/dev/nflasha2` 被判为 1；
- 传进去的标志 = `0` → 除 `/dev/nflasha1`、`/dev/nflasha2` 之外的 vfat 都被判为 1。

### 1.3.1 【2026-09-26 更正】谁、在什么条件下调用它 —— 主流程（`0x893c`）

**这一节是本文件唯一需要更正的地方**：早先我直接把这个判断函数和 `-m full/-m app`
对应起来，得出"app 只格式化 nflasha2"。用修好的反汇编工具重读主流程后，真实调用关系是：

```
0x8946  memset(表缓冲, 0, 0x40180)
0x8952  bl 0x8744                ; getopt：填 filename@0x5138c、mode@0x51388
0x8956  cbnz r0, 0x8960          ; 解析成功才继续
0x8958  bl 0x87f0                ; 否则打印用法
0x895c  movs r0, #1 ; exit       ; exit(1)
0x8960  ldr r1, [0x5138c]        ; 参数 = mount.conf 路径
0x8962  ldr r0, =0x11208         ; 参数 = 表缓冲
0x8966  blx 0x8a94               ; 解析 mount.conf，返回非 0 = 成功
0x896a  cbnz r0, 0x8972
0x896c  adds r0, #1 ; exit       ; 解析失败 -> exit(1)
0x8972  r4 = [0x51388]           ; r4 = mode_flag
0x8976  cbnz r4, 0x898c          ; ★ modeflag != 0（= app）→ 直接跳到收尾
0x8978  r0 = 1 ; call 0x886c     ; 只格式化 nflasha2
0x897e  cmp r0,#0 ; beq 0x896c   ; 失败 -> exit(1)
0x8982  r0 = r4(=0) ; call 0x886c ; 格式化其余 vfat（除 nflasha1）
0x8988  cmp r0,#0 ; beq 0x896c
0x898c  ldr r0, ="[DETAIL][MKFS]done." ; blx puts
0x8992  movs r0,#0 ; exit        ; exit(0)
```

结论（**更正版**）：

* **`-m app`（USER 模式）→ 一次 mkdosfs 都不执行**，只在解析完 `mount.conf` 后打印
  `[DETAIL][MKFS]done.` 并退出；
* `-m full` → 先 `format(flag=1)`（只 nflasha2），再 `format(flag=0)`（其余 vfat），
  合计**除 nflasha1 之外的所有 vfat 分区**。

`us_mkfs.sh` 里还有第二道印证：USER 模式 `exit_flag=1`，脚本在 `ud_wbi_drop.elf` 之后
直接 `test $exit_flag -eq 1 && exit 0`，**跳过了 `dosfsck -Y /dev/nflasha2` 与
`echo "UU" > /setting/sen/smode`**。

**跨机型印证（2026-09-26）**：A6300（ILCE-6300）包里的 `uc_mkfs.elf` 与 A7R2 的
**sha256 完全相同**（`1ed8d6c87f10e18d…`，6,080 字节）→ 也就是说
"USER 模式不格式化任何分区"这条**是两个机型共有的平台行为**，不是 A7R2 的特例。
（两台机器的 `updater.img` 不同，所以脚本层结论仍以 A7R2 那份为准。）

### 1.4 扫描表并执行 mkdosfs（`0x886c`）

```
0x8876  movs     r4, #0
0x88f6  ldr      r3, [pc,#0x40]           ; = 0x11208（表首）
0x88f8  adds     r6, r3, r4
0x88fa  ldrb     r3, [r3, r4]
0x88fc  cbz      r3, #0x890c              ; 表结束
0x8900  mov      r1, r6
0x8902  bl       #0x8820                  ; 上面那个判断
0x8906  cmp      r0, #0
0x8908  beq      #0x88ea                  ; 不格式化 -> 下一条
0x887a  add.w    r3, r6, #0x2000
0x8886  ldr.w    r8, [r3, #8]             ; 表项 +0x2008 = 簇大小(字节)
0x8894  ldr      r2, [pc,#0x80]           ; "mkdosfs -f 1 -s %lu %s"
0x8896  lsr.w    r3, r8, #9               ; 簇大小/512 = 每簇扇区数
0x889c  blx      snprintf
0x88ba  blx      system                  ; 真正执行
0x88ea  add.w    r4, r4, #0x2000
0x88f0  adds     r4, #0xc                 ; 每条记录 0x200c 字节
0x88f2  cmp      r4, r3                  ; r3 = 0x40180
```

`0x40180 / 0x200c = 32` 条记录。`mount.conf` 里 `/dev/nflasha2` 的簇大小是 16384，
所以命令行是 `mkdosfs -f 1 -s 32 /dev/nflasha2`
（这与 `init` 里那条 `/sbin/mkdosfs -s 32 %s` 的兜底修复命令完全一致）。

---

## 2. `init`（`nflasha7/sbin/init`，24,248 字节）

### 2.1 它读哪些"开关文件"（`.rodata` 摘录）

```
/setting/sen/smode            ; us_mkfs.sh 写 "UU"
/setting/mode/dmode           ; change_mode.sh 写开发模式
/setting/env.txt             ; 读进来直接 putenv（环境变量注入点）
/proc/udm/upm_bootmode       ; 与 "ADJUST" 比较
/proc/cmdline                ; 其中扫描 "console=ttyAM0"
/sbin/dosfsck -Y %s
/sbin/mkdosfs -s 32 %s       ; 挂载失败时的兜底格式化
/usr/bin/launch_shell.elf
/bin/ash --login
```

### 2.2 调用点（唯一一处，`work/callers.py` 扫全 `.text` 得出）

```
0000997a  bl  #0x9550        ; 调用 launch_shell()
```

紧接着：

```
0x9988  blx 0x8a70           ; fprintf(stderr, "init %s:(%d): launch_shell() failed...\n")
0x998e  blx 0x8990           ; exit(...)
```

### 2.3 `launch_shell()` 本体（`0x9550`）

```
0x9550  push     {r4,r5,r7,lr}
0x9552  sub      sp, #0x10
0x9558  ldr      r5, [pc,#0x58]      ; 0xa1f8（单字符参数之一）
0x9562  ldr      r3, [pc,#0x54]      ; 0x13ed8（parse_cmdline 设的标志）
0x9564  ldr      r4, [pc,#0x54]      ; 0xa486（另一个单字符参数）
0x9566  ldr      r2, [pc,#0x58]      ; 0xa1b6 = "%s"
0x956a  cmp      r3, #0
0x956c  ite eq / moveq r3, r5 / movne r3, r4
0x9572  blx      snprintf            ; 缓冲只有 2 字节 -> 就是 1 个字符
0x9576  ldr      r3, [pc,#0x4c]      ; 0x13ee4（另一个标志）
0x958a  blx      snprintf            ; 第二个 1 字符参数
0x958e  movs     r1, #1
0x9590  movs     r0, #0x11           ; SIGCHLD
0x9592  blx      signal             ; signal(SIGCHLD, SIG_IGN)
0x9596  ldr      r0, [pc,#0x30]      ; "/usr/bin/launch_shell.elf"
0x9598  bl       0x8ba0             ; access()/stat 检查存在性
0x959c  ldr      r0, [pc,#0x28]      ; 同一路径
0x959e  adds     r2, r7, #4
0x95a0  mov      r3, r7
0x95a2  mov      r1, r0
0x95a4  str      r4, [sp]            ; 第 4 个参数 = NULL
0x95a6  blx      execv             ; execv(path, path, buf2, buf1, NULL)
```

两个单字符参数由 `/proc/cmdline` 里的标志决定——即"命令行里有没有 `console=ttyAM0`"
之类。未逐位确认这两个字符的语义（诚实标注）。

### 2.4 `launch_shell.elf`（5,140 字节）

符号与字符串：

```
main / reopen_fds / do_umount / shell_loop / do_freeramdisk
/dev/ttycons
/dev/console
/initrd
/dev/ram0
/bin/ash
--login
init %s:(%d): shell_loop: can not open %s: errno=%d
init %s:(%d): shell_loop: setsid failed: errno=%d
init %s:(%d): %s: too few args. argc=%d
```

导入函数包含 `setsid / dup2 / tcsetattr / open / execv / fork / signal / umount / wait4`。
整体行为 = 把标准输入输出重定向到 `/dev/ttycons`，`setsid` 后
`execv("/bin/ash", ["/bin/ash","--login"])`：**控制台 root login shell，无密码校验**。

---

## 3. 真机串口日志（触点 8，115200 8N1）

`outputs/sony-recipe-lab/串口工具/日志_串口_20260925_205233.txt`（片段）：

```
[LDEC WARN]Offset for lded_read should be 0, current = 32, please check img
[LDEC WARN]Offset for lded_read should be 0, current = 32, please check img
[ERR] LDEC request error : -1 (retry)
[LDEC WARN]Offset for lded_read should be 0, current = 32, please check img
[LDEC ERR]mumin_devif_wait_trans : -10004
[ERR] LDEC request error : -20 (retry)
[LDEC WARN]Offset for lded_read should be 0, current = 32, please check img
[LDEC WARN]Offset for lded_read should be 0, current = 32, please check img
[ERR] LDEC request error : -1
UDM: bdev_transfer() Line 183: read error: err = -1, pos = 17946112, size = 16384, xferred = 0
```

全日志里**没有**任何 `init %s:(%d):` 输出，也没有 `ash` 提示符 ——
说明这台砖机停在 init 之前（LDEC 读失败阶段），串口 shell 这条路对这台机器已经无效。

---

## 4. 补充：`init` 是**未 strip** 的，符号表直接给出了全部逻辑（2026-09-26 新增）

同一个 `nflasha7/sbin/init` 里还带 `.symtab`，所以不用猜——函数名与地址一一对应：

```
00008bc8  insmod_drivers        000094ac  setup_low_memory_killer
00008ce0  run_bg_process        00009504  set_stack_size
00008d38  mount_partition       00009550  launch_shell
00008ea4  sigchild              000095cc  main
00008ec4  check_forced_senser   000092a0  check_oreore1
00008f34  check_mode_file       000092b4  check_oreore2
00009030  check_qemu            000092c0  check_oreore3
000090cc  check_nfs             00009330  parse_and_set_env
00009158  check_bootmode        00009414  set_oreore_env
000091f8  parse_cmdline         00008b84  profile_exit / 00008ba0 profile_entry
```

顺带两个结论：

1. **initrd 的 `/sbin/init` 与 rootfs 的 `/sbin/init` 字节完全相同**
   （sha256 `7a228edd79dad714…`，24,248 字节），也就是说 initrd 阶段与正式阶段用的是
   同一个程序（所以它同时包含 `pivot_root` 逻辑和 `/usr/bin/launch_shell.elf` 的调用）。
   A6300 是另一份（`aca07fc3a83317e2…`，24,352 字节）。
2. 程序是**带 `-pg` 编译**的（有 `profile_entry`/`profile_exit`），属于工程/调试构建。

### 4.1 `main` 的结尾：`launch_shell()` 是无条件调用

`work/annotate.py` 反汇编 `main`（0x95cc–0x9992）的最后一屏：

```
00009936  bl       run_bg_process          ; 起 bootin.elf / sen.elf / net_cmdd.elf ...
00009946  bl       setup_low_memory_killer
0000995e  bl       profile_entry
00009962  bl       profile_exit
00009966  (由 0x9748 的 bne.w 跳进来)
0000996c  bl       mount_partition
00009972  blx      putenv@@GLIBC_2.4
00009976  bl       profile_exit
0000997a  bl       launch_shell            ; <== 唯一调用点，前面没有任何条件跳转
00009988  blx      fprintf@@GLIBC_2.4      ; "init %s:(%d): launch_shell() failed..."
0000998e  blx      exit@@GLIBC_2.4
```

0x9966 到 0x997a 之间是直落代码，没有 `cbz/bne/beq`，**所以 `launch_shell()` 一定会被调用**；
只有在它返回（也就是 `execv` 失败）时才打印 "launch_shell() failed..." 然后 `exit`。

`launch_shell()` 本体（0x9550–0x95b2）也全是直落代码：

```
0x9562  ldr  r3, [pc,#0x54]   ; 0x13ed8：parse_cmdline 扫到 "console=ttyAM0" 时置 1
0x9564  ldr  r4, [pc,#0x54]   ; 0xa486
0x9566  ldr  r2, [pc,#0x58]   ; "%s"
0x956c  ite/eq/ne             ; 按两个标志各取一个字符
0x9572  blx  snprintf         ; 缓冲 2 字节 -> 就是 1 个字符
0x958a  blx  snprintf         ; 第二个字符
0x9590  movs r0, #0x11
0x9592  blx  signal           ; signal(SIGCHLD, SIG_IGN)
0x9596  ldr  r0, [pc,#0x30]   ; "/usr/bin/launch_shell.elf"
0x95a6  blx  execv@@GLIBC_2.4 ; execv(path, path, buf2, buf1, NULL)
```

### 4.2 `launch_shell.elf`：真正 fork 出一个控制台 root shell

它导入 `fork / wait4 / setsid / dup2 / tcsetattr / execv`，符号名是
`main / reopen_fds / do_umount / shell_loop / do_freeramdisk`，字符串是
`/dev/ttycons`、`/dev/console`、`/initrd`、`/dev/ram0`、`/bin/ash`、`--login`。
即：先卸载 initrd、释放 ram0，然后 fork + `setsid`，在 `/dev/ttycons` 上
`execv("/bin/ash", ["/bin/ash","--login"])`。

**未验证的一点（诚实标注）**：`launch_shell.elf` 会不会在打不开 `/dev/ttycons` 时
直接返回（于是走 "launch_shell() failed..." 分支）、以及那**两个 1 字符参数**是否
用来选择"给不给 shell"，都需要真机才能定。所以"零售机开机就有 root shell"这个推论
属于**强证据但未实测**。

### 4.3 顺带排除一条：init 里那句 `mkdosfs` 不是给 `/setting` 的

`main` 在 0x978a 调到 `check_oreore3`，若标志置位（0x9790 `cbz` 判断），
执行的是：

```
umount( *(r4+0x158) )                                  ; r4 = .data 里的配置表
snprintf(buf, 0x100, "/sbin/mkdosfs -s 32 %s", *(r4+0x154))
system(buf) ; mount_partition(...) ; mount_partition(...) ; system(...)
```

把 `*(r4+0x154)` / `*(r4+0x158)` 解出来是 **`/dev/nflasha11`** 和 **`/log`**：
那是**日志分区的自愈重格式化**，不是 `/setting`。所以"挂载失败就自动格式化 /setting"
这个担心可以排除（`/setting` 的格式化只发生在升级器的 `uc_mkfs -m app` 那一步）。

### 4.4 `oreore`（"自制/开发"）开关

```
check_oreore1 = check_qemu + check_nfs + parse_cmdline   ; 走 qemu/NFS 的开发启动
check_oreore2 = check_mode_file                          ; /setting/mode/dmode
check_oreore3 = check_bootmode + check_forced_senser     ; /proc/udm/upm_bootmode + /setting/sen/smode
```

`main` 在 0x9748 用 `check_oreore1` 的结果决定"跳过本地磁盘那一大段"——
也就是索尼自己的开发环境（NFS 根文件系统）会走捷径。这条路径对我们是安全的：
它**不改任何分区**。

### 4.5 跨机型核对：不是个例

| 机型 | `sbin/init` 大小 | 引用 `/usr/bin/launch_shell.elf` | 有 `ttyAM0` | 有 `ttycons` | `/usr/bin/launch_shell.elf` 存在 |
|---|---|---|---|---|---|
| A7R2 | 24,248 | 是 | 是 | 否（该串在 launch_shell.elf 里） | 是（5,140 字节） |
| A6300 | 24,352 | 是 | 是 | 否 | 是 |

两台机器的 `nflasha15/bin` 里都同时有 `up.sh`、`change_mode.sh`（模式切换 + 开发模式），
说明这套"控制台 shell + 模式文件"是索尼 CE-Linux 相机平台的通用机制，
不是 A7R2 特有的东西——**任何一台同代机器只要能把 RX 接出来，就都有这条通道**。
