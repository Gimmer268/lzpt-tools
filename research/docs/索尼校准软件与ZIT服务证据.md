# 索尼校准软件、Adjust Manual 与 A7R2 ZIT 服务证据

## 结论

这轮查到的不是无关的售后软件，而是能直接解释坏点校准逻辑的证据链：

1. **Adjust Station 是启动器，不是完整校准逻辑。**
2. **每个机型另装一份 Adjust Manual；里面含该机型的校准脚本、界面定义和少量机型数据。**
3. 至少这套 RX100 时代工具里，`SeusEX` 是下层 COM/通信服务，Adjust Manual 通过 `Interop.SeusEX.dll` 调用它。
4. **坏点检测和写表主要是相机端执行的。PC 工具负责设置状态、发 `A_ZIT_*` 命令、等待、检查错误、恢复状态和保存。**
5. A7R2 的 `libObj.so` 中确实存在同一族命令，而且比 RX100 示例多出 `A_ZIT_MOVIE`、`A_ZIT_MASSIVE` 等路线。视频与普通照片的缺陷处理很可能不是简单共用一张表。

## 已核实的名称

- **Adjust Station**：已由公开版本、培训 PPT 和安装数据库确认。V3 通用包主要只是启动器。
- **Adjust Manual**：已由 RX100 机型包及 A7R2 Level 2 维修手册确认。它是每机型独立的支持包。
- **SeusEX**：已由 RX100 Adjust Manual 里的 `Interop.SeusEX.dll` 确认，不是 Google 摘要推测。
- **SeusCAM、DIAdjust、DscAdjust**：本轮没有找到同等强度的原始文件证据，暂按未证实名称处理，不能写进事实前提。

`ma1co` 在 2016 年也明确提到需要带 HASP key 的 `SeusEX` 才能尝试进入旧机型的 service mode：

<https://github.com/ma1co/OpenMemories-Tweak/issues/40#issuecomment-225716349>

## 公开样本与本地证据

### Internet Archive 集合

<https://archive.org/details/sony-adjust-station>

集合中有多个索尼 Adjust Station、Adjust Manual 和其它调整工具。可复核的样本包括：

- `AdjustStation_Ver3.0.zip`，SHA-1 `6d4de39f250fd2ccc2dcda0a096a8d0ec4bd2c9c`
- `DSC-RX100_Series_AM_Ver_1.2_x64.zip`，即 DSC-RX100 的 Adjust Manual
- `Service Adjustment Program ADJUST STATION.ppt`

集合中未发现 ILCE-7RM2/A7R2 对应的 Adjust Manual。RX100 只能证明通用架构和命令族，不能把它的八个 32 位参数直接用于 A7R2。

### 本地 A7R2 Level 2 维修手册

本地项目引用的 ILCE-7RM2 Level 2 维修手册第 4 页明确列出：

- 在数据页使用 `LOAD AND WRITE`、`ADJUSTMENT DATA BACKUP`
- 从 `Adjust Station` 启动 `Adjust Manual`
- 执行 `DESTINATION DATA WRITE`
- `PRODUCT ID & USB SERIAL No. INPUT`
- `Restore Data (Imager DRA Data Reference)`
- `Imager DRA Data Write`
- `Phase Difference AF Check`
- `EVF Data Input`

这证明 A7R2 维修流程依赖的正是这套 Adjust Station / Adjust Manual 体系。

## RX100 Adjust Manual 揭示的软件架构

RX100 包的 MSI/CAB 只是普通压缩安装格式，内部许多关键文件是 UTF-8 明文 XML：

- `*.amcx`：校准流程脚本
- `*.amxl`：界面、菜单、部件与机型映射
- `AdjustControl.csv`：调整块、命令号、参数类型
- `Interop.SeusEX.dll`：.NET 对 `SeusEX` COM 的互操作层

包内 `devchk.exe` 是微软 DevCon 的修改版，导入 SetupAPI，用于设备驱动安装/检查。

### SeusEX 接口

`Interop.SeusEX.dll` 的 COM 接口 `ISeusEXCom` 暴露：

- `Connect` / `Disconnect`
- `AdjustControl`
- `SetACSParameter(s)` / `GetACRParameter(s)`
- `Read` / `ReadS`
- `DataSet` / `GetData`
- `Write` / `Save`
- `Sleep`
- `GetAdjustBlock` / `GetAddress` / `GetPage`
- `ReadBulkTransferTimeOut`

因此 `SeusEX` 确实是连接、寻址、控制、读写和保存的下层服务；`Interop.SeusEX.dll` 本身只是包装层，真正出厂 COM 服务不在这个 ZIP 内。

## RX100 的 CMOS 坏点校准脚本

`cmos_defect_detection_and_check.amcx` 是明文 XML，显示出以下顺序：

1. 连接并选择相机数据、显示九色靶位置框。
2. `G_CHK_CMP`、`G_RESET`，保证上一项处理和复位完成。
3. 发送 `0404/A_ZIT_READY`。
4. 发送 `0404/A_ZIT_TEMP_COMP` 做检测温度检查。
5. 发送 `0404/S_SHD_ONOFF=01`，明确先关闭 SHD 校正。
6. 依次发送多种缺陷校准命令：
   - `A_ZIT_WHITE`
   - `A_ZIT_FD`
   - `A_ZIT_BLINK`
   - `A_ZIT_HL_BRIGHT`
   - `A_ZIT_HL_DARK`
   - `A_ZIT_OF`
7. 每步检查完成码和错误参数；某些步骤有重试次数和等待时间。
8. 恢复 `S_SHD_ONOFF=00`。
9. 通过 camera data release 路径保存，底层实际发 `0603/SAVE`。

`AdjustControl.csv` 还列出同族但该 RX100 脚本未使用的命令：

- `A_ZIT_HS_WHITE`
- `A_ZIT_LV`
- `A_ZIT_SLOW_WHITE`（长秒白缺陷）

这说明工厂软件不是直接向某个坐标表写点，而是让相机固件在特定状态和条件下自行检测、计算并写入调整数据。

## A7R2 固件中已确认的命令

本地 A7R2 `nflasha15` 解包目录的 `lib/libObj.so` 中直接找到以下 ASCII 字符串：

```text
A_ZIT_WHITE
A_ZIT_HS_WHITE
A_ZIT_FD
A_ZIT_HL_DARK
A_ZIT_HL_BRIGHT
A_ZIT_BLINK
A_ZIT_OF
A_ZIT_READY
A_ZIT_MEM_REL
A_ZIT_TEMP_COMP
A_ZIT_LV
A_ZIT_SLOW_WHITE
A_ZIT_ZPH_WHITE
A_ZIT_ZPH_HL
A_ZIT_MOVIE
A_ZIT_MASSIVE
S_ZIT_SET_PARAM
G_SAVE_ADJ_DATA_TO_BKDATA
G_SAVE_CAMSHDOW_TO_BKDATA
S_SHD_ONOFF
C_ZIT_WHITE_HOT
C_ZIT_HS_WHITE_HOT
```

另外还能找到 `G_CHK_CMP`、`G_CHK_ERR_PRM`、`G_RESET`、`SAVE_ALL`、`SAVE_FORCE` 等通用命令字符串。

`libObj.so` 中的部分文件偏移：

```text
0x0b86c14 A_ZIT_WHITE
0x0b86c5c A_ZIT_HS_WHITE
0x0b86ca4 A_ZIT_FD
0x0b86cec A_ZIT_HL_DARK
0x0b86d34 A_ZIT_HL_BRIGHT
0x0b86d7c A_ZIT_BLINK
0x0b86dc4 A_ZIT_OF
0x0b86e9c A_ZIT_READY
0x0b86ee4 A_ZIT_MEM_REL
0x0b8899c S_SHD_ONOFF
0x0b88b4c A_ZIT_TEMP_COMP
0x0b89254 A_ZIT_LV
0x0b8929c A_ZIT_SLOW_WHITE
0x0b89b54 G_SAVE_ADJ_DATA_TO_BKDATA
0x0b89be4 G_SAVE_CAMSHDOW_TO_BKDATA
0x0b89d94 S_ZIT_SET_PARAM
0x0b89f44 A_ZIT_ZPH_WHITE
0x0b89f8c A_ZIT_ZPH_HL
0x0b8ad0c A_ZIT_MOVIE
0x0b8ad9c A_ZIT_MASSIVE
```

`av-cam.bin` 也出现 `S_SHD_ONOFF = %x`、`S_ZIT_LATER_CAP_INFO`，以及大量 ZIT/defect 处理函数和状态：

- `ZIT_SaOpen` / `ZIT_SaStart` / `ZIT_SaClose`
- `ZIT_getDefectCorrectionData` / `ZIT_releaseDefectCorrectionData`
- `detectMassiveDefect`
- `ExecDefectCorrection`
- `LongExpDefectCorr`
- `MovieAdj_SpreadDefectsOverSharedPixels`
- `SetZitLog_DefectLvAndPos` / `SetZitLog_DefectPosNum`

## 已恢复的 A7R2 命令号

`libObj.so` 中有一张连续的 72 字节记录表。每条记录为：

```text
char name[64];
uint16_t 0x01d7;       // ZIT/调整命令常见的标志值
uint16_t reserved_or_flags;
uint16_t adjust_block;
uint16_t command_id_plus_1;  // 内置 adjstctl 对外报告时减 1
```

以相机自带的 `/usr/bin/adjstctl.elf --abid` 实际输出为准，命令编号如下：

| Adjust block | Command ID | 名称 |
|---:|---:|---|
| `0x0404` | `0x0000` | `G_RESET` |
| `0x0404` | `0x0001` | `G_CHK_CMP` |
| `0x0404` | `0x0002` | `G_CHK_ERR_PRM` |
| `0x0404` | `0x0031` | `A_ZIT_WHITE` |
| `0x0404` | `0x0032` | `A_ZIT_HS_WHITE` |
| `0x0404` | `0x0033` | `A_ZIT_FD` |
| `0x0404` | `0x0034` | `A_ZIT_HL_DARK` |
| `0x0404` | `0x0035` | `A_ZIT_HL_BRIGHT` |
| `0x0404` | `0x0036` | `A_ZIT_BLINK` |
| `0x0404` | `0x0037` | `A_ZIT_OF` |
| `0x0404` | `0x0038` | `C_ZIT_WHITE_HOT` |
| `0x0404` | `0x0039` | `C_ZIT_HS_WHITE_HOT` |
| `0x0404` | `0x003A` | `A_ZIT_READY` |
| `0x0404` | `0x003B` | `A_ZIT_MEM_REL` |
| `0x0404` | `0x009C` | `S_SHD_ONOFF` |
| `0x0404` | `0x00A2` | `A_ZIT_TEMP_COMP` |
| `0x0404` | `0x00BB` | `A_ZIT_LV` |
| `0x0404` | `0x00BC` | `A_ZIT_SLOW_WHITE` |
| `0x0404` | `0x00E0` | `G_SAVE_ADJ_DATA_TO_BKDATA` |
| `0x0404` | `0x00E1` | `G_LOAD_BKDATA_TO_CAMSHDOW` |
| `0x0404` | `0x00E2` | `G_SAVE_CAMSHDOW_TO_BKDATA` |
| `0x0404` | `0x00E7` | `C_LONG_DARKLEVEL_CHK` |
| `0x0404` | `0x00E8` | `S_ZIT_SET_PARAM` |
| `0x0404` | `0x00EA` | `A_DFE_DDRCHK` |
| `0x0404` | `0x00EB` | `A_DARK_LEVEL_LEFT_RIGHT` |
| `0x0404` | `0x00EE` | `A_ZIT_ZPH_WHITE` |
| `0x0404` | `0x00EF` | `A_ZIT_ZPH_HL` |
| `0x0480` | `0x0001` | `A_ZIT_MOVIE` |
| `0x0480` | `0x4002` | `S_DFE_REG_ACCESS` |
| `0x0480` | `0x0003` | `A_ZIT_MASSIVE` |
| `0x0421` | `0x00E0` | `SAVE_ALL` |
| `0x0421` | `0x00E1` | `SAVE_FORCE` |

这纠正了手工读取原始记录时把内部存储值直接当成对外命令号的错误。共用命令的编号与 RX100 表一致
（例如 `A_ZIT_WHITE=0x0031`、`S_SHD_ONOFF=0x009C`），但具体 payload 和操作顺序仍不能未经验证就复用。

## 已恢复的 PC 侧调用协议

从 RX100 Adjust Manual 的 .NET IL 可恢复出命令发送逻辑：

1. `AdjustControl.csv` 为 `(adjust_block, command_name)` 查到 `command_id`、请求类型和参数个数。
2. 参数类型如 `P4,8` 表示 8 个 32 位整数；每个参数通过
   `ISeusEXCom.SetACSParameter(offset, width, value)` 写入请求缓冲。
3. 二进制数据通过 `ISeusEXCom.SetACSParameters(offset, length, byte[])` 写入。
4. 最后调用 `ISeusEXCom.AdjustControl(adjust_block, command_id, total_length)`。
5. `AdjustControlCheck` 随后读取 `GetRESParam`，检查完成、错误码或返回参数，并按脚本重试与等待。

也就是说，上层服务调用明确分成：

```text
设置 ACS 请求参数/二进制 payload
    -> AdjustControl(block, id, payload_length)
    -> 读取结果参数
    -> 根据脚本判断完成/错误/重试
```

`SeusEX` 原生服务负责将这三步通过设备的调整通道发给相机；该原生实现不在公开的 RX100 ZIP 内。

## A7R2 本机自带的 `adjstctl.elf`

A7R2 的 `nflasha15` 本来就带有：

- `/usr/bin/adjstctl.elf`，版本 `1.7 @ Feb 18 2019 14:20:49`
- `libtestcmd.so`
- `libosal_uipc.so`

它的命令行用法为：

```text
adjstctl.elf [options] <adjust_block> <adjust_code> [size]:[data] ...

--ver                 显示 testcmd 版本
--ifile <file>       从文本文件读 payload
--ibfile <file>      从二进制文件读 payload
--obfile <file>      把二进制响应写到文件
--abid               列出本机支持的调整块和命令号

size: b|w|d|digit
data: decimal、0x 十六进制或字符串
```

因此不需要先猜 USB 包格式：相机自带工具已经能把 block、command ID 和任意长度 payload 通过
OSAL 发送给正常系统里的调整服务。`--ver`、`--abid` 是静态输出；真实命令需要正常系统里的服务正在运行。

工作区已有正常系统 PMCA 探针源码：

```text
work/probe-app/src/com/gimmer268/a7r2probe/ProbeActivity.java
```

它把 `adjstctl.elf` 与所需 glibc/OSAL 库作为资产复制到相机可写目录，再由子进程运行，因而能在
PMCA App 环境中访问正常系统的 OSAL 服务。此前升级器环境里 `READLOG/READCONFIG` 返回 `255`，
证明问题在运行环境，不是命令号。

### 新的只读探针 v0.5

已修复旧 v0.4 启动时对空 `runtimeDir` 调用 `getAbsolutePath()` 的崩溃，并生成：

```text
work/probe-app/out/A7R2-Adj-Probe-v0.5.apk
SHA-256 53460988438e15205948a1681d83d0fe0553d782c3e6201f43baac1fe1c95436
```

新增的两项仅查询状态，不含 ZIT、SHD、SAVE、READCONFIG 写路径：

```text
0x0404 0x0001   G_CHK_CMP
0x0404 0x0002   G_CHK_ERR_PRM
```

同时保留 `--ver`、`--abid`、BLOG 和 READCONFIG 显示，并为子进程加了 15 秒超时保护。APK 已通过
v1 签名和 `apksigner verify`，**尚未在相机上运行 v0.5**。

### v0.5 实机结果与修正

在正常系统运行 v0.5 后，第 3、4 项都返回：

```text
java.lang.IllegalStateException: no writable runtime directory
```

因此它没有启动 `adjstctl`，也不是调整服务的拒绝。PMCA 沙箱不允许该 App 写入候选的
SD/cache/data 路径，而自带 glibc 运行库解压后约 3 MB，不适合放入仅约 1 MiB 的私有目录。

已切换到已有的轻量 JNI 方案：`A7R2-UIPC-Probe` 不复制 glibc，而是在 App 进程内
`dlopen("/system/lib/libosal_uipc.so")`，直接构造并向 `0x000301d7` 队列发送同样的消息。

新构建：

```text
work/uipc-probe/out/A7R2-UIPC-Probe-v0.6.apk
SHA-256 b657b8cd05df564d64158ac8aaa40d630a3be99d427657647b19067616e680f9
```

v0.6 选项：

1. Native ABI self-test（检查 `libosal_uipc.so` 符号和 `/dev/uipc`）
2. `G_CHK_CMP 0x0404/0x0001`
3. `G_CHK_ERR_PRM 0x0404/0x0002`
4. Drain pending reply
5. Exit

查询发送后等待 1.5 秒再读取回复。**v0.6 已安装到相机，待用户重启并从机内 App 菜单运行。**

### v0.6 实机结果

v0.6 在 A7R2 正常系统成功运行：

- `System.loadLibrary("a7r2uipc")` 成功；
- `dlopen("/system/lib/libosal_uipc.so")` 成功；
- 找到了 `sal_valloc_msg_wait`、`osal_snd_msg`、`osal_rcv_msg_tmo` 等符号；
- `/dev/uipc` 打开成功，`errno=0`；
- 两条消息的 `osal_valloc_msg_wait`/`osal_snd_msg` 都返回成功，确实排入 `0x000301d7`。

但旧 JNI 猜测的回复队列 `0x00dc0000` 没有消息：

```text
No pending reply: recv rc=-1022 errno=0 msg=0x0
reply_stat rc=0 q=0 cb=0 flags=0x0 sync=0
```

对 `testcmd_sndmsg` 和 `osal_snd_msg` 的反汇编表明旧 JNI 把协议理解错了：

- `message[-4]` 应当是 timeout，不是自定义 reply queue；
- 索尼 `testcmd_sndmsg` 使用 `osal_snd_sync_msg(type, message)`，回复由同一个 message buffer 返回；
- 旧 JNI 使用异步 `osal_snd_msg` 并自造 `0x00dc0000`，服务自然没有向这个不存在的队列回复。

已构建修正版：

```text
work/uipc-probe/out/A7R2-UIPC-Probe-v0.7.apk
SHA-256 9b848f7431d2e7a51ce2fa16d5cba35f79e0f9538cf7d9a6255f14738eb06a89
```

v0.7 改为：

1. `osal_valloc_msg_wait(0x000301d7, ..., 0x140, 1)`
2. 按 adjstctl 0x8ae0 函数填充请求头；
3. `message[-4] = 5000 ms timeout`；
4. 调用 `osal_snd_sync_msg(0x000301d7, message)`；
5. 从同一缓冲取回复并显示 hex。

**v0.7 尚未安装成功**：v0.6 运行后相机停在 MTP/App Install 模式，安装器返回
`Unknown rest message type: 0x504f`；需断开 USB、重启相机后重新连接再安装。

### v0.7 实机成功（原图 + handler 双重复核版）

v0.7 重装后，A7R2 正常系统对两条无 payload 查询都发生了同步缓冲区回写。自检同时确认：

```text
libosal_uipc.so=loaded
sync=0x403badc
/dev/uipc=open-ok errno=0
```

2026-12-25 的照片先纠正了旧抄录的首字节；Gemini 的离线 handler 分析又纠正了主机侧对
CMP offset 12–15 的误读。原图为实机照片 `MVIMG_20261225_173736.jpg`（CMP）和
`MVIMG_20261225_173750.jpg`（ERR）；完整复核见
`outputs/sony-recipe-lab/GEMINI-回传-响应字段与ZIT-handler-20261225.md`。

相机屏幕显示的 96 字节如下（每行 16 字节，后四行全零）：

```text
G_CHK_CMP (0x0404/0x0001)
08 01 01 00 04 00 00 00 00 00 00 00 01 00 00 00
00 00 00 00 00 00 00 00 04 04 01 00 00 00 00 00
00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00

G_CHK_ERR_PRM (0x0404/0x0002)
08 01 01 00 04 00 00 00 00 00 00 00 30 01 00 00
00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
```

服务端在 `av-cam.bin`，不在 `lib_libObj.so`。两个 handler 已经由机器码直接闭合：

| 偏移 | 含义 | CMP | ERR_PRM |
|---|---|---:|---:|
| byte 0 | 响应标记，handler 写 `0x08` | `0x08` | `0x08` |
| byte 1 | 结果/接收标志；CMP 显式写 1，ERR 保留请求 1；忙拒绝会写 `0x88` | `0x01` | `0x01` |
| u16 @ 2 | 原样保留的事务序号 | `0x0001` | `0x0001` |
| u32 @ 4 | 请求原有字段；handler 不修改 | `4` | `4` |
| u32 @ 8 | handler 清零 | `0` | `0` |
| **u32 @ 12** | **响应 payload 长度** | **`1`** | **`0x130`=304** |
| byte @ 16 | CMP 的 1 字节 payload：0=空闲/完成、1=忙；ERR 的拷贝区从这里开始 | `0` 或 `1` | `g_err_buf` |
| @ 24 | CMP handler 完全不碰；ERR 的 304 字节拷贝覆盖到这里 | 原请求 `0404 0100` 残留 | 当前屏幕段为零 |

精确入口：

- CMP：`av-cam.bin` Thumb `0x437f17c4`；它在 `0x437f17da` 把 `u32@12` 写 1，只在
  `msg+0x10` 写忙闲字节，从不读写 offset 24。
- ERR_PRM 与 G_CHK_8BYTE_ERR_AND_PRM 共用 `0x437f15f4`；它在 `0x437f160c` 把
  `u32@12` 写 0x130，并把 `g_err_buf` 的 304 字节复制到 `msg+0x10..msg+0x13f`，因此覆盖
  offset 24。两者在分发表里没有第二参数区分 handler。
- `lib_libObj.so` 的 `0x0077e79c` 客户端显式校验 u16@0=`0x0108`、u32@12=1，并比较
  byte@16 与期望状态，独立验证了协议。

所以旧记录中的“`u32@12` 是状态/错误返回字”已彻底纠正：那里是长度。CMP 的 offset 24
也不是远端主动回显，而是原地同步消息中未被 handler 覆盖的请求残留。ERR 的 304 字节
`g_err_buf` 才会覆盖原请求；当前可见段为零不代表整个运行态缓冲区永远全零。

`reply bytes=340` 是另一个记账值：v0.7 申请 `0x140` 字节，即 320 字节；`osal_msg_size`
返回 340（十进制，多 20 字节 OSAL 开销），既不是 0x140 的等值十进制，也不是业务回复
长度。业务长度只看 offset 12。

**关键结论：正常系统内的本地 OSAL/JNI 通道已经成功到达调整命令服务。A7R2 本地路径不需要
经过 PC 侧 `SeusEX` / HASP 即可发送命令并收到同步响应。**

### 异步 worker 与 `S_ZIT_SET_PARAM`（Gemini 续作，主机侧复核）

`0x437f1c8c` 把 `0x140` 字节请求复制到 `0x44032450`，再由 `0x4386f080` 处理。
`0x4386f1fc` 会把 `msg+0x1c` 起 `0x124` 字节原样复制到 `0x44075c58`，该层不做 ZIT
字段解包；具体参数在后续宏步 handler 中读取。命令映射由 `0x4386ef8c` 完成：

| 命令 | block/code | internal event |
|---|---:|---:|
| `A_ZIT_WHITE..OF` | `0404/0031..0037` | `0xa004` |
| `A_ZIT_MOVIE` | `0480/0001` | `0xa004` |
| `A_ZIT_READY` | `0404/003a` | `0xa005` |
| `A_ZIT_MASSIVE` | `0480/0003` | `0xa015` |

`a004` 的常规 ZIT 与 MOVIE 共用一套异步 FSM 宏框架，`a015` 是 MASSIVE 的独立事件序列。
`A_ZIT_TEMP_COMP (00a2)`、`S_SHD_ONOFF (009c)` 不在这一分支的 37 项映射表里，当前入口仍
未闭合。反汇编还显示 `G_CHK_CMP` 读取的 `0x4415ce18` 与 FSM 内部 `0x4415f46d` 不是同一个
字节；完成回调与这些标志的精确清除关系仍需继续追。

`S_ZIT_SET_PARAM` 已完全拆开为运行态 RAM 命令，不是持久校准写入器：

```text
参数 0：r0，0=读，非 0=写
参数 1：r1，id 0..3（外层限制；底层 5 项表允许 0..4）
参数 2：r2，24 位打包 p0 | p1<<8 | p2<<16
RAM 表：0x441bc9a4，每项 0x10 字节
写字段：表项 +0x08 / +0x0a / +0x0c 三个 uint16
```

5 个内核模板：

| id | offsets 结构 | center_idx | kernel_count | 初始 p0,p1,p2 |
|---:|---|---:|---:|---|
| 0 | 3×3 | 4 | 9 | 5,10,10 |
| 1 | 3×3 | 4 | 9 | 5,10,10 |
| 2 | 5×5 | 12 | 25 | 10,1,1 |
| 3 | 9×9 | 40 | 81 | 21,1,1 |
| 4 | 9×9 | 40 | 81 | 81,1,1 |

`0x43720858`/`0x43720898` 仅操作此 RAM 表；`detectMassiveDefect` 会按 id 选择其中一项。
因此 `S_ZIT_SET_PARAM` 可以改变 massive 缺陷检测的邻域/参数，但不会直接改坏点修正表，
也不会自行保存。完整报告见
`outputs/sony-recipe-lab/GEMINI-回传-异步worker与ZIT链-20261225.md`。

### 第三阶段：完成回调、分层 FSM 与读取端索引

报告见 `outputs/sony-recipe-lab/GEMINI-回传-FSM宏步与实时取景桥-20261225.md`。主机侧已
抽查关键函数与表项：

- `0x4388f64c` 是周期步进器，直接调用点 `0x437fa8bc`。`0x040e/040f/0414/0415` 不是 C++
  地址，而是分层子状态事件；它们指向 `0x43ccb2fe / 0x43ccca32 / 0x43ccc474 /
  0x43ccc3ea` 等较底层字节码序列。
- 完成回调 `0x437f2714` 的顺序是：先把 304 字节结果复制到 `g_err_buf=0x440322dc`，再清
  `0x4415ce18/19/15/1a` 忙标志；调用点在 `0x4386f43e`。因此 `G_CHK_CMP` 从 1 回到 0
  可确认结果区已经落地并释放该轮忙标志；它具体对应 `0x2001` 还是 `0x2004` 的完整上游
  关系仍待补充。
- `A_ZIT_TEMP_COMP` 与 `S_SHD_ONOFF` 会先进入 `0x437f1c8c` 异步队列，但在 37 项表中查不到，
  `0x4386ef8c` 返回 `0xa000` 后走 `0x4386f0d4` 特殊分支；其实际业务 handler 仍未知。
- `ZIT_getDefectCorrectionData 0x43721d10` 的两个直接调用者 `0x43ba6898`/`0x43ba69e0`
  分别填 0x94 字节结构并交 4 槽管理器 `0x43ba6ca2`、2 槽管理器 `0x43bc8082`。
- `MovieAdj_SpreadDefectsOverSharedPixels 0x4371d250` 只出现在函数表项 `0x441bc7f0`，
  说明它是视频缺陷转换模块的一部分，但还没有追到实时帧读取位置。

第三阶段仍未把字节码落到最终 ZIT 成员函数，也没有找到能解释“持久表改了但高 ISO 视频
亮点仍在”的明确缓存切换点。下一步应聚焦字节码执行器和上述 0x94 字节结构，不要再重复
扫描已经闭合的命令分发表。

### 第四阶段：VM 字节码与 key 缓存旁路

第四份回传见
`outputs/sony-recipe-lab/GEMINI-回传-字节码执行器与实时帧消费者-20261225.md`。
主机侧已复核执行器与两个 key 比较点：

- `0x43bba3de` 逐条读取 16 位字节码：bit15=0 时把该字写入 VM 寄存器区 `vm+0x1a+...`，
  bit15=1 时停在屏障；`0x43bba3fe` 跳过屏障继续。该脚本是在写 `regs[0..12]` 的分阶段
  状态快照，不是直接 C++ 调用流。
- `0x437fa960` 会读取 `regs[0,2,1,3,5,4,6,8,10,9,12,11]` 并写入一个 12×u16 状态块；
  另一下游位于 `0x438f004e` 附近。还需从 `0x437fa9e6`/`0x438f0104` 继续追到实际 ZIT
  硬件/RAM 对象。
- `0x43ba6ca2`（4 槽）比较 `mgr->key` 与 `desc->key`；相等便从 `0x43ba6cb6` 返回，跳过
  `0x43a66e78` 的槽写入。
- `0x43bc8082`（2 槽）在 `0x43bc80a4` 相等时跳过 `0x43aa6f5c` 的两槽上传，但仍进入
  `0x43bc8106` 的附加参数处理，可能调用 `0x43bc8048`；不是整函数立即返回。

这提供了很强的“key 不变 → 不重载槽位”候选机制，但尚未证明这两个缓存管理器处理的就是
我们改动的 ZIT 映射，也没有恢复 `desc[0]` 的 key 生成规则。因此目前只能把它列为解释
“持久区改了但实时画面未变”的高优先级假设，不能当已证实根因。

### key 生成规则与缺陷校正路径（主机侧继续验证）

`0x43721a10` 生成的 `desc[0]` 不是数据哈希。它把以下元数据压成一个 u32：

- 运行态全局 u16 低 8 位；
- mode 低 4 位、两个标志位；
- 另一运行态 u16 的低 2 位；
- 对象/通道号低 8 位；
- 模式/类型低 7 位和最后标志位。

它不读取 ZIT 坏点行或数据内容。`ZIT_getDefectCorrectionData` 自身引用的日志明确包含
`ADJ+USR Merge`、`Can't find LongExpCap Correction DATA`、`buildLongExpCapData_DDC`
等，说明返回的 0x94 结构确实属于缺陷/长曝光校正数据，而非无关影像参数。mode=0 结果交
4 槽管理器，mode=1 结果交 2 槽管理器；4 槽实例由 `0x43822994` 返回 `0x44055f86` /
`0x44055f90`。

因此它可以在同一开机周期内解释“内容已变但上下文 key 未变 → 槽位不重新上传”。

最终检查补充：

- 4 槽实例 `0x44055f86/0x44055f90` 和 2 槽实例 `0x4409df8c` 都没有独立 key 归零接口；
  它们只在首次初始化清零，以及 key 不相等时写新 key。
- `desc[0]` low 8 bits 来自全局版本号 `0x4410f9e6`。`0x43721a5c(1)` 会递增它；六个
  调用点中只有 `0x437192ee`、`0x4371944a` 传 1，另外四处传 0 不自增。
  `0x43721a84` 则在两个运行态模式字段改变时更新 key 元数据。
- 因而自动失效存在，但由模式/状态触发，不校验数据内容。直接绕过程序写持久区可能没有
  触发它，但这只适用于同一开机周期。

**冷启动边界：** 重启后管理器 key 为 0，首个 `desc[0]` 通常非 0，必然重写槽。因而缓存
不能单独解释“重启后九个亮点仍在”。当前首要嫌疑回到实际读到的 ADJ/USR/LongExp 源数据
及写入位置/格式，而不是永久缓存。

### 更根本的路径问题：LV 可能不执行 ZIT_get

`ZIT_getDefectCorrectionData` 只有两个直接调用，均位于 DFE/RawTrans 取帧链；附近阶段
名为 `LongExpDefectCorr`、`Stage_DfeRawTrans`、
`Stage_Branch_LoadLongExpDefCorData`。主处理对象 `+0x630` 作为 rt11 查找键，构造时是 1，
运行态处理器可写为 7/10/11，而 rt11 静态首键没有 10/11；若命中查找失败，函数直接退出。

因此必须验证：普通 EVF/LV 刷新是否根本不经过这个函数。若是，则静态 ZIT 表只影响特定
拍照/长曝光/录制取帧，不能修实时预览亮点；这与干净基线中多次改表仍未消除原九点相符。
目前是强候选，仍需运行态确认 `+0x630` 值及 LV 调用是否命中。

硬件落点也吻合：4 槽路径的 `0x43a66e78` 最终调用
`Acl::CAMHEAD_Z1C::setDefectPt`；2 槽路径的 `0x43aa6f5c` 最终进入
`ImgDdcSetter::loadDefectPos` 装载 ZPD/DDC SRAM。它们属于成帧 DFE/DDC 校正链，而不是
已证实的显示预览刷新链。

## 对当前坏点问题的直接含义

1. **不能继续把坏点表视为一个简单可任意改写的坐标数组。** 官方流程有准备、温度检查、关闭 SHD、分类型检测、保存到 BackupShadow、再提交的完整状态机。
2. **视频很可能有独立校准路线。** A7R2 自身存在 `A_ZIT_MOVIE`、`A_ZIT_MASSIVE`，应优先追它们，而不是只研究普通拍照 ZIT 表。
3. **温度相关很可能是真的。** 工具显式执行温度检查，固件有 `C_IMAGER_TEMP_CHK`、`A_ZIT_TEMP_COMP`；这与低 ISO 逐渐显现、半按快门突然变化的观察可做进一步对照，但还不能单独证明多温度表机制。
4. **我们过去可能漏了 SHD 状态。** 官方在检测缺陷前关掉 SHD，之后恢复；若普通取景有 SHD 校正叠加，直接向目标行写值可能被后续校正、缓存或保存状态遮蔽。
5. **保存路径也可能不对。** 官方先将调整结果写入 Shadow，再 `G_SAVE_ADJ_DATA_TO_BKDATA`，最后提交 `SAVE`。仅 BKWR + reboot 不覆盖这条语义。

## 尚未拿到的关键部分

- A7R2 专用 Adjust Manual 或至少它的 `.amcx`、`AdjustControl.csv`
- `A_ZIT_WHITE`、`A_ZIT_MOVIE`、`A_ZIT_MASSIVE` 的请求 payload 字段、取值范围和返回对象
- `0x43ccb2fe/0x43ccca32/0x43ccc474/0x43ccc3ea` 字节码的逐条解释及最终成员函数
- `A_ZIT_TEMP_COMP`、`S_SHD_ONOFF` 在 `0xa000` 特殊分支之后的真实业务 handler
- 0x94 字节结果的类型、`desc[0]` key 来源，以及 `0x437fa9e6`/`0x438f0104` 下游是否就是
  ZIT 缺陷校正硬件/RAM；在这条对应未证实前，key 缓存只能列作候选解释
- `detectMassiveDefect` 结果如何进入 Shadow/Backup 和实时取景/视频缓存
- `g_err_buf`（`0x440322dc`）304 字节运行态结构各字段的完整定义

## 下一步优先级

1. 从 `0x437fa9e6` 与 `0x438f0104` 继续追 VM 寄存器的下游消费者，确认它们最终访问的是
   普通视频管线状态还是 ZIT 缺陷校正对象。
2. 确认 `ZIT_getDefectCorrectionData` 返回的 0x94 结构类型、key 生成来源，以及 key 相等
   跳过的槽位是否就是实时坏点/缺陷校正槽；在此之前不把缓存旁路当作根因。
3. 定位 `A_ZIT_TEMP_COMP`、`S_SHD_ONOFF` 在 `0xa000` 特殊分支后的真实 handler。
4. 寻找同代 ILCE 机型或 A7R2 的 Adjust Manual；RX100 包的数值参数不可直接复用，但 XML
   结构和保存顺序可作为强模板。

## 现在已明确的执行路线

### 路线 A：经原厂 AdjustControl 协议调用

1. 在 A7R2 上进入能接收 `AdjustControl(adjust_block, command_id, length)` 的调整会话。
2. 建立请求缓冲：
   - `P4,8` 类命令按 8 个 32 位数准备 32 字节 payload；
   - 先从 A7R2 自己的命令处理函数或完整 A7R2 Adjust Manual 取得准确参数，不能直接使用 RX100 的数值。
3. 已证实可运行的两条查询是：
   - `G_CHK_CMP` = `0x0404/0x0001`
   - `G_CHK_ERR_PRM` = `0x0404/0x0002`
   响应长度在 offset 12；CMP 的状态是 `msg+0x10` 的一个字节（0=空闲/完成，1=忙）。
4. 只有先把异步入队和 ZIT handler 的参数/写入对象静态闭合，才考虑瞬态序列：
   - `G_RESET`
   - `A_ZIT_READY`
   - `A_ZIT_TEMP_COMP`
   - `S_SHD_ONOFF=01`
   - 单步目标命令，例如 `A_ZIT_MOVIE` 或 `A_ZIT_MASSIVE`
   - 恢复 `S_SHD_ONOFF=00`
5. 在任何持久写入前，绝不调用 `G_SAVE_ADJ_DATA_TO_BKDATA`、`SAVE_ALL`、`SAVE_FORCE`。先以断电即恢复的标准完成 RAM-only 验证，并保存可核对的校准区备份。

### 路线 B：从 A7R2 固件内部触发

如果拿不到/不能运行原生 `SeusEX`，就在 A7R2 的用户态/SWD 调试通道中：

1. 入口层已定位：`0x437f1c8c -> 0x4386f080 -> 0x4386ef8c`，下一步解 FSM 宏；
2. `A_ZIT_MOVIE` 已映射为 `0xa004`，`A_ZIT_MASSIVE` 已映射为 `0xa015`；继续追宏步到具体成员函数；
3. 反编译各宏步读取 `0x44075c58` 的代码，恢复每个命令的参数数量、字段和允许范围；
4. 在仿真的请求对象或只读探针上验证入口，再考虑真机 RAM-only 调用；
5. 最后才沿 `CameraAdjustData -> BackupShadow -> Backup` 路径验证保存。

### 第一个真正有区分度的实验

不是继续盲改 `01320001/04` 的坐标，而是先确认：

```text
A_ZIT_MOVIE 的参数/处理函数
它写入或返回的对象
它是否改变普通实时取景与视频共用的缺陷缓存
```

现有映射已证明 MOVIE 使用常规 `0xa004` FSM 事件、MASSIVE 使用独立 `0xa015` 事件，但两者最终是否写同一 ZIT 对象仍未知。下一个有区分度的目标是把 `0xa004` 与 `0xa015` 的宏步分别落到具体成员函数和输出缓冲区。

## 安全边界

- 未运行下载的校准安装器或可执行文件，只做了静态解包和文本/PE/.NET 分析。
- RX100 的数值参数不能直接发给 A7R2；这些命令涉及服务模式、缺陷校正和持久校准区。
- 当前只读研究不改变相机状态。
