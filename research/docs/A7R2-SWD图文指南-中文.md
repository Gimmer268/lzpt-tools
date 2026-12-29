# ILCE-7RM2（α7R II）SWD 调试与恢复：中文图文指南

> 本文翻译整理自公开仓库
> [PrintStructor/sony-cxd90014-swd-recovery](https://github.com/PrintStructor/sony-cxd90014-swd-recovery)
> 及其 [α7R II 实机恢复记录](https://github.com/PrintStructor/sony-cxd90014-swd-recovery/blob/main/docs/a7rii-bootloop.md)。
> 原案例是在 FW 4.01 的 α7R II 上处理启动循环；操作有硬件损坏风险，仅供研究与查阅。

## 1. 这套设备能做什么

- 通过 ARM CoreSight 访问 CXD90014 主 SoC 的 SWD 调试口。
- 只读读取运行中的内核日志和 Android 日志，不要求先让相机正常进入 Android 或 USB 模式。
- 在启动循环时暂停/调整 Loader3 启动上下文，让相机强制进入 Sony 升级器模式。
- 已公开验证的读数为：

```text
DPIDR              0x3ba02477
AP0                AHB-AP，运行中访问物理内存
AP1                APB-AP，ROM table 位于 0x80000000
Cortex-A5 调试单元  0x80110000 / 12000 / 14000 / 16000
```

它首先是一套“恢复/观察设备”，并不等同于 imaging 侧 ZIT 内部状态的直接读取接口。

## 2. 所需器件

| 器件 | 公开方案中的选择 | 说明 |
|---|---|---|
| SWD 探针板 | Waveshare RP2040-Zero | 标准 Raspberry Pi Pico（RP2040）也可作为同类方案 |
| 探针固件 | Raspberry Pi `debugprobe` | CMSIS-DAPv2；公开记录使用 2e8a:000c、FW 2.0.0 |
| 串联电阻 | 约 100 Ω × 2 | 分别串在 SWCLK、SWDIO 线上 |
| 接触件 | 缝衣针、细线 | 原案例只用针尖点触测试点，相机板上不焊接 |
| 接地 | 鳄鱼夹 | 接主板螺丝或金属机壳 |
| 电脑工具 | OpenOCD 0.12.0 | 公开仓库附有 A7R II 配置和脚本 |

RP2040 刷入 `debugprobe` 固件后，对目标相机的接线使用 **GPIO2/GPIO3**，不是用 Pico 板载调试排针去接相机。

## 3. 主板位置

测试点在 ILCE-7RM2 主板 **SY-1058、A 面、IC6000 左侧**，通常需要移开散热片。

![A7R II 主板与 SWD 测试点总览](swd-guide-images/a7rii_board_overview_swd.jpg)

- 蓝色框是主 SoC **IC6000**。
- 黄色框是紧挨主芯片左侧的两个小测试点 **CL1100 / CL1101**。

拆机后的整体布局：

![拆机后的 A7R II 布局](swd-guide-images/a7rii_teardown.jpg)

## 4. 精确接线

| SWD 信号 | 相机测试点 | IC6000 球位 | 接 RP2040 |
|---|---|---|---|
| SWCLK | CL1100 | W25，两个点中偏下 | GP2 经约 100 Ω |
| SWDIO | CL1101 | W26，偏上、靠 R6127 | GP3 经约 100 Ω |
| GND | 主板螺丝或机壳 | — | 探针 GND |
| FIQ | CL1102 | — | **禁止连接** |
| 电源 | — | — | **禁止接探针 3V3/5V** |

相机该区域 IO 电平为 **3.15 V，`D_3.15V_MSS`**。只连接 SWCLK、SWDIO、GND，不要让探针向相机供电。

## 5. 探针实物和接触方式

公开方案使用 Waveshare RP2040-Zero 和 Raspberry Pi `debugprobe` 固件：

![RP2040 SWD 探针实物](swd-guide-images/diy_rp2040_zero_swd_probe.jpg)

时钟/数据线各自串联约 100 Ω，并与地线绞在一起：

![带串联电阻的探针线](swd-guide-images/diy_needle_leads_with_series_resistors.jpg)

缝衣针焊接在细软线上，固定在帮助焊接夹具中，用针尖压在测试点上：

![缝衣针探针特写](swd-guide-images/diy_sewing_needle_probes_closeup.jpg)

实际点触 CL1100 / CL1101：

![缝衣针接触 CL1100 和 CL1101](swd-guide-images/a7rii_needles_on_testpoints.jpg)

完整探针、固定架和接地夹：

![完整探测装置](swd-guide-images/a7rii_probing_setup.jpg)

公开记录称：针尖位置放稳后，在 1 MHz 下也能位级准确通信，读取速度约 43 KiB/s，与 100 kHz 结果一致。

## 6. 软件验证顺序

仓库 `tools/` 中提供了 α7R II 的 OpenOCD 配置，建议按原始记录从只读开始：

1. 刷 `debugprobe` 固件，确认电脑识别为 CMSIS-DAPv2。
2. 使用 `stufe1_identifizieren.cfg` 识别 DP/AP，核对 `DPIDR=0x3ba02477`。
3. 使用 `stufe2*_nur_lesen` / `kernel_log` / `klog_alog` 等只读配置。
4. 可读取的 A7R II FW 4.01 物理地址：

```text
0x834e0000   持久内核日志 klog
0x8345ffc0   Android log_main / log_events / log_radio
```

这两个区域在暖启动之间会保留内容，可用于定位启动崩溃。

## 7. 启动循环恢复流程摘要

原案例是一台装入了图标类型不兼容的 PMCA App 后，每约 6.3 秒重启一次的 α7R II。作者：

1. 用 SWD 只读读取 Linux 日志，确认 `ScalarALauncher` 因 XML Drawable 不是 BitmapDrawable 而崩溃；
2. 在 Loader3 启动时调整寄存器 `r0`，强制进入 Sony 升级器模式；
3. 通过 PMCA updatershell 挂载 `/mnt/app`；
4. 备份后删除有问题的 APK 和对应 Dalvik cache；
5. 相机重新正常进入 MTP 模式。

这类“改启动寄存器”是暂态操作，不写闪存；但具体 Loader3 地址必须按固件/机型校验，不能把 a5000/A6000 地址套到 α7R II。

## 8. 安全禁忌

- **不要连接 CL1102（FIQ）。**
- **不要让探针 3V3/5V 接触相机电源或 SWD 口。**
- 拆机前断开电池并防静电；确认电池排线和主板螺丝位置后再上电。
- 探针滑动短路比通信失败更危险；先用内窥/放大照片定位，固定好针尖再接触。
- 不要照搬其他 CXD90014 机型的 Loader3 地址。
- SWD 可访问主 CXD90014/Arm 系统，但公开案例没有证明它能直接读取 imaging/ZIT 内部状态。

## 9. 图片来源

所有照片均来自上述公开仓库 `docs/images/`，已下载到本目录的 `swd-guide-images/`。原仓库还附有 OpenOCD 配置、脚本和脱敏日志。
