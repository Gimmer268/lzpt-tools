# GEMINI 回传：A7R2 异步 worker 与 ZIT 参数/结果对象链路分析（2026-12-25）

> 严格只读离线分析。未连接相机、USB、升级器或任何在线服务；未修改 APK、固件、校准数据、Git 或现有报告。

## 0. 输入校验

- 文件：`work\a7r2fw\unpacked\firmware.tar_unpacked\0700_part_image\dev\nflasha3_unpacked_unpacked\av-cam.bin`
- SHA-256：`a7ba80fca928a77c47d6b99c8f64660992d9f59f4a0852ead1d715aaa1e8b417`（与任务书一致）
- 加载基址：`0x43541000`（`VA = file_offset + 0x43541000`）

---

## 1. 主任务 A：异步工作缓冲消费路径

### 1.1 调用链总览（机器码证实）

```text
sync msg (0x44032450, 0x140 bytes)
  -> 0x437f1c8c (通用异步入队 handler, 置忙标志 0x4415ce18 / 0x4415ce15 / 0x4415ce19)
  -> 0x4386f080(msg)
       ├─ 读取 block = u16[msg+0x18], code = u16[msg+0x1a], params = msg+0x1c
       ├─ 检查分支字节 flag9b = *(uint8_t*)(*(uint32_t*)(GOT+0x4434) + 0x9b)
       │    (GOT = 0x441fb350, GOT[0x4434] = 0x44033290)
       ├─ 0x4386f1fc(0x44075c54, block, code, msg+0x1c)  // 保存命令与参数
       ├─ 0x4386ef8c(block, code) -> internal_cmd_id
       ├─ 若 internal_cmd_id == 0xa000:
       │    └─ 0x437f2814(0xafff) 或置位 0x4415f432 并退出(0x3003)
       └─ 否则:
            ├─ 置位 *(uint8_t*)0x4415f432 = 1
            ├─ (flag9b==0 时) 调用 0x4388f878 并写入 *(uint8_t*)0x4415f430
            └─ 0x4388f5d4(internal_cmd_id)  // 触发有限状态机 (FSM)
                 ├─ 检查忙标志 *(uint8_t*)0x4415f46d
                 │    └─ 若为 1: 打印 "Warning! Now rocessing... req[%d]" 并上报事件 0xf002
                 ├─ 0x43bba468(0x44080218, cur_state, internal_cmd_id) // 查转移合法性
                 │    └─ 非法: 打印 "Error! Can't Transfer Request cur_state[%d] req[%d]"
                 └─ 合法: *(uint32_t*)0x44080210 = internal_cmd_id; *(uint8_t*)0x4415f46d = 1
  -> 后台 FSM 步进器 0x4388f64c
       ├─ 0x43bba494(0x44080218, cur_state, event_id) // 查 16 字节转移表 (0x441d3f84..)
       ├─ 0x43bba4f0(0x44080218)                      // 读取宏指令序列 (opcode, arg)
       └─ 序列结束时 (0x4388f6be -> 0x43bba4da):
            └─ 状态为 0x02 / 0x3f 时发送事件 0x2001；状态为 0x08 时发送事件 0x2004 (bl 0x439862bc)
```

### 1.2 `(block, code) -> internal_cmd_id` 精确映射（机器码证实）

由 `0x4386ef8c` 查表得出：

- **`block = 0x0404`（`flag9b == 0`）**：37 项（`0x25`）8 字节表 **`0x43c99718`**
- **`block = 0x0480`（`flag9b != 0`）**：3 项表 **`0x43c996b0`**

| 命令 | `block/code` | `internal_cmd_id` | FSM 表项（`0x441d3fa4..`） | 宏序列地址 | 首条宏指令 `(opcode, arg)` |
|---|---:|---:|---|---|---|
| `A_ZIT_WHITE..OF` | `0x0404/0x0031..0x0037` | `0xa004` | state `0x02`/`0x08` → `0x4389066c` | `0x43ccd22e` | `(0x0001, 0x040e)` |
| `A_ZIT_LV` / `A_ZIT_SLOW_WHITE` | `0x0404/0x00bb`, `0x00bc` | `0xa004` | 同上 | `0x43ccd22e` | `(0x0001, 0x040e)` |
| `A_ZIT_ZPH_WHITE` / `HL` | `0x0404/0x00ee`, `0x00ef` | `0xa004` | 同上 | `0x43ccd22e` | `(0x0001, 0x040e)` |
| **`A_ZIT_MOVIE`** | `0x0480/0x0001` | **`0xa004`** | **与常规 `A_ZIT_*` 完全共用 `0xa004`** | `0x43ccd22e` | `(0x0001, 0x040e)` |
| **`A_ZIT_READY`** | `0x0404/0x003a` | **`0xa005`** | state `0x02`/`0x08` → `0x43890678` | `0x43cccec4` | `(0x0001, 0x040f)` |
| `A_ZIT_MEM_REL` | `0x0404/0x003b` | `0xa006` | 未见于 `0x441d3f84..0x441d4224` | — | — |
| **`A_ZIT_MASSIVE`** | `0x0480/0x0003` | **`0xa015`** | state `0x02`/`0x08` → `0x4389069c` | `0x43cccf96` | `(0x0001, 0x0414)`、`(0x0001, 0x0415)` |
| `A_ZIT_TEMP_COMP` | `0x0404/0x00a2` | **未出现在 37 项表 `0x43c99718`** | 返回 `0xa000` | — | 未证实（可能仅在同步/另一分支） |
| `S_SHD_ONOFF` | `0x0404/0x009c` | **未出现在 37 项表 `0x43c99718`** | 返回 `0xa000` | — | 未证实（可能仅在同步/另一分支） |

### 1.3 参数缓冲复制（机器码证实）

`0x4386f1fc(dst=0x44075c54, block, code, params=msg+0x1c)`（关键指令 `0x4386f368..0x4386f378`）：

```armasm
0x4386f368: strh r5, [r4]          ; dst+0x00 = code (u16)
0x4386f36a: strh r6, [r4, #2]      ; dst+0x02 = block (u16)
0x4386f36c: adds r0, r4, #4        ; dst+0x04
0x4386f36e: mov  r1, r7            ; msg+0x1c
0x4386f370: mov.w r2, #0x124       ; 固定拷贝 0x124 (292) 字节
0x4386f378: b.w  #0x4393b050       ; memcpy
```

即：**在 `0x4386f1fc` 分发层不对 `A_ZIT_READY` / `A_ZIT_MOVIE` / `A_ZIT_MASSIVE` 的参数字段做解包**，而是统一把 `msg+0x1c..0x13f` 原样复制到 `0x44075c58`（供后续宏步函数按需读取）。各命令具体的字段偏移/宽度需在宏步 handler 内逐一确认（当前**未证实**）。

### 1.4 忙标志与 `G_CHK_CMP` 的关系（机器码证实 + 部分未证实）

- **已证实**：
  - `0x437f1c8c`（同步入队）置位三个字节：`0x4415ce18`、`0x4415ce15`、`0x4415ce19`（当 `code == 0` 时另置 `0x4415ce1a`）。
  - `G_CHK_CMP (0x437f17c4)` 只读取 **`*(uint8_t*)0x4415ce18`** 作为 `msg[0x10]` 返回值（`0`=空闲，`1`=忙）。
  - `0x4388f5d4`（FSM 触发）维护独立的 FSM 忙标志 **`0x4415f46d`**，并在请求已在进行时输出 `"Warning! Now rocessing... req[%d]"`。
  - `0x4386f080` 另置位 **`0x4415f432`** 与 **`0x4415f430`**。
  - `0x4388f64c` 在 FSM 完成（状态回到 `0x02`/`0x3f`/`0x08`）时调用 `0x439862bc(4, 0x2001/0x2004, 0, 0)` 发送完成事件。
- **未证实**：
  - 精确清除 `0x4415ce18` / `0x4415ce15` / `0x4415ce19` 的回调位于 `0x437f158a..0x437f28c8` 区间内的多处事件 handler（已定位 36 处 PC-rel 引用），但尚未逐个区分哪一处对应 `0x2001` vs `0x2004` 完成事件。

---

## 2. 主任务 B：钉死 `S_ZIT_SET_PARAM`（机器码证实）

完整调用链：

```text
0x43b9fc12 (sync handler, 0x0404/0x00e8)
  -> 读取 r0 = u32[msg+0x1c], r1 = u32[msg+0x20], r2 = u32[msg+0x24]
  -> 0x43720cb4(r0, r1, r2)
       ├─ 若 r1 > 3: 打印 "ZitSetParam: id:%d is undefined" (0x43d9ad7a), 返回 -1
       ├─ 若 r0 == 0: 尾调用 0x43720898(r1)       // getter
       └─ 若 r0 != 0: 尾调用 0x43720858(r1, r2)   // setter
  -> 返回值写入 u32[msg+0x10], msg[0]=8, msg[1]=1, u32@8=0, u32@12=4
```

### 2.1 参数定义与内存结构（机器码证实）

- `r0`：**读写模式**（`0` = 读取，`!= 0` = 写入）。
- `r1`：**参数表索引 `id`**（`0x43720cb4` 限制 `0..3`；底层 `0x43720898`/`0x43720858` 允许 `0..4`；越界返回 `-1`）。
- `r2`：**24 位打包参数 `(p0 | (p1 << 8) | (p2 << 16))`**，按 3 个字节拆开后分别写入 `uint16_t` 字段 `+0x08`、`+0x0a`、`+0x0c`。

底层表基址：`GOT[0x5ee8]` = **`0x441bc9a4`**（每项 `0x10` 字节，共 5 项）：

```c
struct ZitKernelParam {
    const int16_t *offsets_ptr; // +0x00 (邻域坐标偏移数组指针)
    uint16_t center_idx;        // +0x04 (中心点索引)
    uint16_t kernel_count;      // +0x06 (邻域像素总数)
    uint16_t p0;                // +0x08 (r2 byte 0)
    uint16_t p1;                // +0x0a (r2 byte 1)
    uint16_t p2;                // +0x0c (r2 byte 2)
    uint16_t pad;               // +0x0e
};
```

实测镜像初始值（且通过读取 `offsets_ptr` 内容确认邻域尺寸）：

| `id` | 地址 | `offsets_ptr` | 实测邻域结构 | `center_idx` | `kernel_count` | 初始 `(p0, p1, p2)` |
|---:|---|---|---|---:|---:|---|
| 0 | `0x441bc9a4` | `0x43cb2894` | **3×3 邻域** `(-1,-1)..(1,1)` | 4 | 9 | `(5, 10, 10)` |
| 1 | `0x441bc9b4` | `0x43cb2894` | **3×3 邻域** `(-1,-1)..(1,1)` | 4 | 9 | `(5, 10, 10)` |
| 2 | `0x441bc9c4` | `0x43cb2830` | **5×5 邻域** `(-2,-2)..(2,2)` | 12 | 25 | `(10, 1, 1)` |
| 3 | `0x441bc9d4` | `0x43cb28b8` | **9×9 邻域** `(-4,-4)..(4,4)` | 40 | 81 | `(21, 1, 1)` |
| 4 | `0x441bc9e4` | `0x43cb28b8` | **9×9 邻域** `(-4,-4)..(4,4)` | 40 | 81 | `(81, 1, 1)` |

### 2.2 是否影响 Shadow / Backup / 持久校准？（机器码证实）

- **否。** `0x43720858` / `0x43720898` **只读写运行态 RAM 表 `0x441bc9a4` 的 `+0x08/+0x0a/+0x0c` 三个半字**，不触及 Backup、Shadow、NAND 或任何硬件寄存器。
- 与 `detectMassiveDefect` 的直接关联（机器码证实）：`0x43720b9e..0x43720baa` 同样通过 `GOT[0x5ee8]` 取 `0x441bc9a4 + (id << 4)` 存入全局指针作为当前检测核配置。

### 2.3 本地 Unicorn 安全调用可行性（强证据推断）

- `0x43720cb4`（`r0=0` 只读）和 `0x43720898` 无锁、无硬件访问、无副作用，只需映射：
  1. `av-cam.bin` 代码段（`0x43720858..0x43720ce0`）；
  2. GOT `0x441fb350` 处的 `[+0x5ee8] = 0x441bc9a4`；
  3. 表 `0x441bc9a4..0x441bc9f4`；
  4. 少量栈空间与 `0x43986b6c`（日志）空桩。
- 若实机只读探测：`S_ZIT_SET_PARAM` 的 `r0=0, r1=0..3, r2=0` 是**代码证实的纯 RAM 读取**，但按本次任务边界未在相机上执行。

---

## 3. 主任务 C：连回视频与实时取景路径（静态证据链）

### 3.1 已由机器码证实的连接点

1. **`A_ZIT_MOVIE` 与常规 `A_ZIT_*` 共用 FSM 事件 `0xa004`；`A_ZIT_MASSIVE` 走独立事件 `0xa015`**
   - `0x0480/0x0001 A_ZIT_MOVIE` → `0xa004` → 宏序列 `0x43ccd22e`（首步 `(0x0001, 0x040e)`）→ 关联子表 `0x441d100c / 0x441d10cc` (`0x43ccb2fe`)。
   - `0x0480/0x0003 A_ZIT_MASSIVE` → `0xa015` → 宏序列 `0x43cccf96`（首步 `(0x0001, 0x0414)`、`(0x0001, 0x0415)`）→ 关联子表 `0x441d14dc` (`0x43ccc474`) / `0x441d14fc` (`0x43ccc3ea`) / `0x441d15ac` (`0x43cca874`)。
   - 因此 **`A_ZIT_MOVIE` 与 `A_ZIT_MASSIVE` 是两条不同的 FSM 宏序列**（强证据推断：前者走常规缺陷检测框架，后者走大块/成片缺陷检测路线）。
2. **`detectMassiveDefect`（`0x43720b90..0x43720c80`）直接消费 `S_ZIT_SET_PARAM` 的 `0x441bc9a4` 邻域核表**（已由 `0x43720b9e..0x43720baa` 证实）。
3. **`ZIT_getDefectCorrectionData`（`0x43721d10`）只有两个直接 BL 调用者**：`0x43ba6898` 和 `0x43ba69e0`。
4. **`MovieAdj_SpreadDefectsOverSharedPixels`（`0x4371d250`）无直接 BL 调用者**（仅可能经函数指针表/虚表调用，当前未定位间接引用点）。

### 3.2 对象级静态流程图（标注证据等级）

```text
[已证实] 外部 UIPC 0x000301d7
   ├─ S_ZIT_SET_PARAM (0x0404/0x00e8) ──> 0x43b9fc12 ──> 0x43720cb4 ──> RAM 表 0x441bc9a4 (3x3/5x5/9x9 核)
   │                                                                           │
   │                                                                           ▼ [已证实]
   │                                                              detectMassiveDefect (0x43720b90)
   └─ A_ZIT_READY/MOVIE/MASSIVE ──> 0x437f1c8c ──> 0x4386f080 ──> FSM 0x4388f5d4/0x4388f64c
                                                                       ├─ 0xa005 (READY)   -> 0x43cccec4
                                                                       ├─ 0xa004 (MOVIE)   -> 0x43ccd22e
                                                                       └─ 0xa015 (MASSIVE) -> 0x43cccf96
                                                                               │
                                                                               ▼ [未证实桥接]
                                                                  缺陷表写入 / Shadow / Backup / 实时取景缓存
```

### 3.3 仍缺的桥接证据（明确未证实，避免臆测）

1. 宏指令解释器对 `(0x0001, 0x040e / 0x040f / 0x0414 / 0x0415)` 查表 `0x441d100c..0x441d15ac` 之后跳转到的具体 C++ ZIT 成员函数尚未逐一展开。
2. `detectMassiveDefect` 的检测结果输出缓冲区最终如何回写到 Backup 属性（`0x01320000..05`）或 Shadow 表，以及实时取景/视频是否存在独立缓存失效开关，当前证据尚不足以闭合，不能断定“改持久表为何不影响实时取景”。
3. `0x437f158a..0x437f28c8` 区间内 36 处 `0x4415ce18` 引用中，精确清除 `G_CHK_CMP` 忙标志的那一处完成事件分支尚未单独剥离。

---

## 4. 走不通的路径（供主机侧避坑）

1. **在 `0x4386f1fc` 找各 `A_ZIT_*` 命令的独立参数解包**：没有，该层统一执行 `memcpy(0x44075c58, msg+0x1c, 0x124)`。
2. **在 `0x43c99718`（37 项 `0x0404` 异步表）找 `A_ZIT_TEMP_COMP (0x00a2)` 或 `S_SHD_ONOFF (0x009c)`**：两者均不在此表，返回 `0xa000`。
3. **搜索 `MovieAdj_SpreadDefectsOverSharedPixels (0x4371d250)` 的直接 BL 调用者**：全镜像为 `[]`，它通过间接指针调用。
4. **把 `S_ZIT_SET_PARAM` 当作写持久校准表的入口**：已证伪，它只读写运行态 RAM 邻域核参数表 `0x441bc9a4`。
