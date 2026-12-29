# PrintStructor CXD90014 SWD 仓库评估

仓库：<https://github.com/PrintStructor/sony-cxd90014-swd-recovery>  
核查提交：`cd017e6a977f4202c9b8802dd36ddd5b4c6dee3c`

## 1. 与当前 A7R2 问题的直接关系

这不是另一型号的泛泛 SWD 教程。其 `docs/a7rii-bootloop.md` 明确记录：

- ILCE-7RM2 / SY-1058 主板 / FW 4.01；
- RP2040-Zero + Raspberry Pi debugprobe (CMSIS-DAP)；
- SWCLK/CLD 等识别为 CXD90014 Cortex-A5 ×4，DPIDR
  `0x3ba02477`；
- 在不焊板、只靠缝衣针点触的条件下，以 1 MHz 稳定访问；
- 相机正常运行时可不停止 CPU，经 AHB-AP 直接读 DRAM 中的内核
  `klog` 与 Android logger；
- 通过只改 Loader3 现场 CPU 寄存器强制进入 Sony updater，再用
  `pmca-console updatershell` 删除导致循环启动的应用，最终正常启动。

这第一次给当前主线提供了可用的运行态观测入口。之前靠 PTP 属性和影像只能
反推“idle 与半按不同”，不能判明是否调用 `DfeCore::SetParam`、
`Img_imgSgc::SetMode` 或 ZIT 两槽；SWD 可在真实地址设硬件断点或读 RAM。

## 2. 可复用的硬件结论

SY-1058 side A、IC6000 左上：

| 测试点 | 信号 | 接线 |
|---|---|---|
| CL1100 | SWCLK | RP2040 GP2，串 100 Ω |
| CL1101 | SWDIO | RP2040 GP3，串 100 Ω |
| GND | 地 | 机壳/主板螺丝 |

IO 域为 `D_3.15V_MSS`，**不得把探针 3V3/5V 接到板上**。CL1102 是
FIQ，不接。探针固件为 Raspberry Pi debugprobe / CMSIS-DAPv2
(`2e8a:000c`)。

仓库同时把 Multi-Terminal 第 8 触点确认为 `DEBUG_UART0_TXD`、115200；
但其系统命令行 `console=ttynull`，正常启动/该 boot-loop 场景中 UART 只
输出一个 NUL，并不是连续的 UART 控制台。这也解释了此前只测到 TX 空闲
电平或单字节，不能据此控制相机。

## 3. 对恢复能力的核实

该项目的 A7R2 恢复过程：

1. Loader3 运行于 RAM `0xc01f0000`；
2. 读回校验 5 段代码，防止把 A5000/A6000 地址误用于 A7R2；
3. 在 `0xc01f15a2 (cmp r0,#0)` 设断点，将表示 updater 文件缺失的
   `r0=-302` 临时改为 0；
4. `set_bootmode` 安全网为 `0xc01f152c`，仅当
   `lr==0xc01f1737` 时写 `r0=3`；
5. 到 `0xc01f1362` 后全部撤断点恢复，约 35 秒后 USB 枚举
   `054c:03e2`；
6. 用 updatershell 删除故障 APK、dalvik-cache 与 lib，再断电重启。

它证明 A7R2 的 SWD 强制升级器路线已经实机闭合，且不需要写固件或
NAND。它没有提供 BootROM/Loader/NAND 设备 dump，也没有解决校准数据
或固定亮点；它解决的是“能观察、能恢复”。

## 4. 对当前坏点主线的具体用法

最有价值的下一步不是立刻写寄存器，而是**断点观察**：

1. 先只读 Stage 1，确认本机 DPIDR/AP/ROM table 与仓库一致；
2. 正常启动 A7R2，挂 SWD，不接 3V3，不先用 56 kΩ；
3. 先复现仓库的运行态只读 `klog`/`alog` 读取，确认接线可靠；
4. 在以下函数设置单个硬件断点，观察正常 idle、半按、释放：
   - `0x4370d8a8` `DfeCore::SetParam`
   - `0x43713640` DFE 资源分发
   - `0x4370f3d5` `Img_imgSgc::SetMode`
   - `0x43721d10` `ZIT_getDefectCorrectionData`
5. 命中时只读寄存器与调用栈，不写寄存器；记录是否 idle 命中、半按是否
   增加命中、传给 `SetMode` 的 mode/DDC 参数。

注意这些是 `av-cam` 的用户态 VA。AHB-AP 直接读物理 RAM 前要先通过
当前进程页表/TTBR0 转成 PA；不能把 VA 当 PA。硬件断点则由带 MMU 的
CPU 取指，可直接使用 VA，更适合先确认路径。

若需要读 `0x441bc606/607`、四/二槽 manager key、SplitEE 的三块工作
缓冲，也应由断点停下后沿页表翻译读取，而不是盲扫整个 1 GB 物理 DRAM。

## 5. 风险与边界

- 开盖和针尖点触可能短路或刮伤；100 Ω 串阻与共地必须保留，不能接
  探针电源，先接 GND，再接触 CLK/IO。
- 暂时 halt CPU 设断点会暂停相机，可能触发 watchdog；应先用仓库已有
  可恢复流程证明 updater 强制路径，再短暂观察。
- 该仓库不包含设备专有 dump；公开文档只给地址/哈希，不应要求对方上传
  含设备序列或校准数据的整片镜像。
- 不应混用 A5000/A6000 的 Loader3 地址；A7R2 自身地址先回读校验。

## 6. 结论

这是当前最有用的外部突破：它把问题从“继续猜代码是否在 idle 执行”变成
“用已验证的 A7R2 SWD 接线，在 `DfeCore::SetParam/SetMode` 设只读命中
断点”。它不直接消除坏点，但能把缺失的运行态证据补齐；同时其
updatershell 强制恢复链可作为后续任何高风险实验的兜底。

