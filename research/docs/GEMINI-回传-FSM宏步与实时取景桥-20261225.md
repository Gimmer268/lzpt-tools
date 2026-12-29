# GEMINI 回传：FSM 宏步、忙标志清除与实时取景桥接（第三阶段，2026-12-25）

> 严格只读离线分析。未连接相机、USB、升级器或在线服务；未运行任何校准命令；未修改 APK、固件、校准数据、Git 或现有文档。

## 0. 输入校验

- 文件：`work\a7r2fw\unpacked\firmware.tar_unpacked\0700_part_image\dev\nflasha3_unpacked_unpacked\av-cam.bin`
- SHA-256：`a7ba80fca928a77c47d6b99c8f64660992d9f59f4a0852ead1d715aaa1e8b417`（与任务书一致）
- 加载基址：`0x43541000`（`VA = file_offset + 0x43541000`）

---

## 1. 主任务 A：FSM 宏解释器与编码格式

### 1.1 编码格式与解析机制（机器码证实）

1. **FSM 步进器 `0x4388f64c` 的唯一直接调用者**：**`0x437fa8bc`**（`0x437fa8b8: add r5, pc; mov r0, r5; bl #0x4388f64c`）。
2. **`0x43bba4f0` 与 `0x43bba4da` 并非函数指针分发器，而是 16 位状态/子事件序列读取器**：
   ```armasm
   ; 0x43bba4f0 (取当前步目标 ID)
   ldr    r0, [r0, #8]             ; seq = fsm->cur_seq
   cbz    r0, #0x43bba4fa
   ldrh   r3, [r0]                 ; r3 = seq[0] (首元素为偏移/索引，如 1)
   ldrh.w r0, [r0, r3, lsl #1]     ; 返回 seq[r3] (uint16_t 子事件/状态 ID)
   bx     lr

   ; 0x43bba4da (取完成态返回值)
   ldr    r2, [r0, #0xc]           ; idx = fsm->cur_idx
   ldr    r3, [r0, #8]             ; seq = fsm->cur_seq
   ldrh.w r0, [r3, r2, lsl #1]     ; 返回 seq[idx]
   bx     lr
   ```
3. **两级表结构**（`.data.rel.ro`）：
   - **一级表** `0x441d3fa4..0x441d4224`（每项 16 字节：`{ cur_state, event_id, factory_fn, next_state }`）：
     - `0xa004` (`A_ZIT_WHITE..OF`, `A_ZIT_MOVIE`)：state `0x02`/`0x08` → `0x4389066c` → 序列 **`0x43ccd22e`** (`{ 0x0001, 0x040e, ... }`)
     - `0xa005` (`A_ZIT_READY`)：state `0x02`/`0x08` → `0x43890678` → 序列 **`0x43cccec4`** (`{ 0x0001, 0x040f, ... }`)
     - `0xa015` (`A_ZIT_MASSIVE`)：state `0x02`/`0x08` → `0x4389069c` → 序列 **`0x43cccf96`** (`{ 0x0001, 0x0414, 0x0001, 0x0415, ... }`)
   - **二级表** `0x441d1000..0x441d15b0`（同样是 16 字节项，为 **分层子状态机转移表**，而非直接 C++ 成员函数指针）：

| 二级表项地址 | 原始 4×u32（小端） | 解析 |
|---|---|---|
| `0x441d1000` | `43ccbef8 00000002 00000002 0000040e` | state `0x02` + `0x040e` 关联子序列 `0x43ccb2fe` |
| `0x441d1010` | `43ccb2fe 00000020 0000040e 00000002` | `0x040e` → 子序列 `0x43ccb2fe`，next_state **`0x20`** |
| `0x441d1040` | `43ccc496 0000000d 00000002 0000040f` | state `0x02` + `0x040f` |
| `0x441d1050` | `43ccca32 00000011 0000040f 00000002` | `0x040f` → 子序列 `0x43ccca32`，next_state **`0x11`** |
| `0x441d14d0` | `43ccbeb6 00000004 00000002 00000414` | state `0x02` + `0x0414` |
| `0x441d14e0` | `43ccc474 00000011 00000414 00000002` | `0x0414` → 子序列 `0x43ccc474`，next_state **`0x11`** |
| `0x441d14f0` | `43ccca18 0000000d 00000008 00000414` | state `0x08` + `0x0414` |
| `0x441d1500` | `43ccc3ea 00000010 00000414 00000008` | `0x0414` → 子序列 `0x43ccc3ea`，next_state **`0x10`** |

   因此 **`0x040e`、`0x040f`、`0x0414`、`0x0415` 是分层子状态机的内部事件/状态 ID，不是直接的函数地址或数组下标**。

### 1.2 FSM 结束判定与完成事件（机器码证实）

在 `0x4388f6b8..0x4388f6e2` 中：
- 序列执行完且 `0x43bba4da` 返回新状态后：
  - 若新状态为 **`0x02`（空闲）或 `0x3f`**：调用 `0x439862bc(4, 0x2001, 0, 0)`；
  - 若新状态为 **`0x08`**：调用 `0x439862bc(4, 0x2004, 0, 0)`。
- **未证实部分**：`0x2001` 与 `0x2004` 在业务命名上的精确区别（如“回到待机态” vs “回到另一准备态”）无符号名；目前只能证实两者分别对应目标状态 `0x02/0x3f` 与 `0x08`。

---

## 2. 主任务 B：检测输出与关键引用点

### 2.1 `ZIT_getDefectCorrectionData`（`0x43721d10`）的两个直接调用者（机器码证实）

全镜像仅两个直接 BL 调用点：**`0x43ba6898`** 与 **`0x43ba69e0`**，两者结构高度对称：

1. **调用者 1（`0x43ba6870..0x43ba68c6`）**：
   - 清零栈上 **`0x94` 字节**结构体（`sp + 0x14`）；
   - 调用 `0x43721d10(sp+0x14, [r7], r5, mode=0, ...)`；
   - 随后将同一 `0x94` 字节结构体交给 **`0x43ba6ca2`**（4 槽资源管理器）；
   - 当 `(r5 - 3) > 1` 时，另调用 **`0x43ba6c2e`**（写对象 `+0x3c00` 位域偏移）。
2. **调用者 2（`0x43ba69b8..0x43ba6a0e`）**：
   - 清零栈上 **`0x94` 字节**结构体（`sp + 0x18`）；
   - 调用 `0x43721d10(sp+0x18, [r6], r5, mode=1, ...)`；
   - 随后将同一 `0x94` 字节结构体及两个 `u16`（`[sp+0xac]`, `[sp+0xae]`，来自 `[[sp+0xdc]+0x12/+0x14]`）交给 **`0x43bc8082`**（2 槽管理器）。

### 2.2 `MovieAdj_SpreadDefectsOverSharedPixels`（`0x4371d250`）的唯一间接引用点（机器码证实）

- 直接 BL 调用者：`[]`（无）。
- 指针引用：`0x4371d251`（Thumb）在全镜像中 **仅出现 1 次**：**`0x441bc7f0`**。
- 其所在表（8 字节项 `{ uint32_t fn_ptr; uint32_t tag_or_flag; }`）：
  ```text
  0x441bc7d8: 0x4371c8dd  tag=0xff
  0x441bc7e0: 0x4371c729  tag=0xff
  0x441bc7e8: 0x4371c6a5  tag=0xff
  0x441bc7f0: 0x4371d251  tag=0xff   <-- MovieAdj_SpreadDefectsOverSharedPixels
  0x441bc7f8: 0x4371c3c9  tag=0xff
  0x441bc800: 0x4371c4cd  tag=0xff
  0x441bc808: 0x4371d201  tag=0xff
  0x441bc810: 0x4371ced5  tag=0x0b
  0x441bc818: 0x4371ce35  tag=0xff
  ```
- 相邻函数均落在同一视频/坏点转换模块 `0x4371c3c9..0x4371d251` 内。

### 2.3 `detectMassiveDefect` 与 `S_ZIT_SET_PARAM`（机器码证实，承接第二阶段）

- `detectMassiveDefect`（`0x43720b90..0x43720c80`）通过 `GOT[0x5ee8]` 直接索引 RAM 邻域核表 **`0x441bc9a4 + (id << 4)`**（`3×3` / `5×5` / `9×9`）。
- 仍**未证实**：分层子状态机 `0x43ccb2fe` / `0x43ccca32` / `0x43ccc474` 最终落到的最底层 C++ 成员函数指针，以及检测结果写回 Backup/Shadow 的具体函数。

---

## 3. 主任务 C：实时取景/视频读取端现状与对象级图

```text
[已证实] 0x000301d7 请求
   ├─ S_ZIT_SET_PARAM (0404/00e8) -> 0x43b9fc12 -> 0x43720cb4 -> RAM 核表 0x441bc9a4
   │                                                                 │
   │                                                                 ▼ [已证实]
   │                                                    detectMassiveDefect (0x43720b90)
   └─ A_ZIT_READY/MOVIE/MASSIVE -> 0x437f1c8c -> 0x4386f080 -> 0x4388f5d4 -> 0x4388f64c (caller: 0x437fa8bc)
                                                                 ├─ 0xa005 (READY)   -> 0x43cccec4 -> 0x040f -> 0x43ccca32 (state 0x11)
                                                                 ├─ 0xa004 (MOVIE)   -> 0x43ccd22e -> 0x040e -> 0x43ccb2fe (state 0x20)
                                                                 └─ 0xa015 (MASSIVE) -> 0x43cccf96 -> 0x0414/0415 -> 0x43ccc474/0x43ccc3ea

[已证实] 读取/打包侧
   ZIT_getDefectCorrectionData (0x43721d10)
     ├─ caller 0x43ba6898 (mode=0) -> 0x94B struct -> 0x43ba6ca2 (4 槽) / 0x43ba6c2e (+0x3c00)
     └─ caller 0x43ba69e0 (mode=1) -> 0x94B struct -> 0x43bc8082 (2 槽)
   MovieAdj_SpreadDefectsOverSharedPixels (0x4371d250) <- 唯一间接表项 0x441bc7f0

[未证实桥接]
   分层 FSM 子状态机叶节点 -> 写入 Backup (01320000..05) / Shadow / 实时取景缓存的具体回调与 reload 标志
```

关于“修改持久 `01320001/04` 未消除高 ISO 视频亮点”：本阶段仍未在静态代码中找到明确的 Shadow/Backup 切换点或缓存失效标志，因此**不能**在报告中把“缓存未失效”或“实时路径不读该表”升级为机器码证实结论。

---

## 4. 主任务 D：忙标志清除回调与 `TEMP_COMP` / `SHD_ONOFF`

### 4.1 `0x4415ce18 / 15 / 19 / 1a` 的精确清除函数（机器码证实）

函数 **`0x437f2714`**（全镜像唯一直接 BL 调用者：**`0x4386f43e`**）：

1. **先拷贝 304 字节结果到 `g_err_buf`（`0x440322dc`）**：
   ```armasm
   0x437f2742: ldr   r0, [pc, #0xac]    ; -> 0x440322dc (g_err_buf)
   0x437f2744: mov   r1, sb             ; 完成事件携带的结果缓冲
   0x437f2746: mov.w r2, #0x130         ; 304 字节
   0x437f2750: blx   #0x43a5eb80        ; memcpy
   ```
2. **再按 `[0x44033290 + 0x89]` 清除忙标志**（`0x437f2768..0x437f2782`）：
   - `r4 = 0x4415ce18`（`G_CHK_CMP` 读取的字节）
   - `r7 = 0x4415ce19`
   - `r6 = 0x4415ce15`
   - `r5 = 0x4415ce1a`
   ```c
   if (*(uint8_t*)(0x44033290 + 0x89) == 1) {
       *(uint8_t*)0x4415ce18 = 0;
   } else {
       *(uint8_t*)0x4415ce19 = 0;
       if (*(uint8_t*)0x4415ce15 == 0) {
           *(uint8_t*)0x4415ce18 = 0;
           *(uint8_t*)0x4415ce1a = 0;
       }
   }
   ```
3. **安全判定结论（机器码证实）**：
   - `g_err_buf`（`0x440322dc`）的 `0x130` 字节拷贝严格发生在 **`0x4415ce18` 清零之前**；
   - 因此 **`G_CHK_CMP` 从 `1` 变回 `0` 足以证明本轮异步作业的结果缓冲已更新且忙标志已释放**。
   - **未证实**：`0x4386f43e` 具体由 `0x2001` 还是 `0x2004` 触发，尚未继续追 `0x4386f43e` 的上层调用链。

### 4.2 `A_ZIT_TEMP_COMP` 与 `S_SHD_ONOFF` 的真实入口（机器码证实）

两者**都在 `0x0404` 分发表中**（与之前“不在异步表”的说明做精确澄清）：

- `S_SHD_ONOFF (0x0404/0x009c)`：表项 `[145]`，idle **`0x437f1c8d`**（异步入队），busy **`0x43b9f8d7`**（拒收桩）。
- `A_ZIT_TEMP_COMP (0x0404/0x00a2)`：表项 `[149]`，idle **`0x437f1c8d`**（异步入队），busy **`0x43b9f8d7`**（拒收桩）。
- 它们进入 `0x437f1c8c -> 0x4386f080 -> 0x4386ef8c` 后，因不在 37 项 `0x43c99718` FSM 映射表内，**`0x4386ef8c` 返回 `0xa000`**，转而走 `0x4386f0d4..0x4386f0e2` 分支（调用 `0x437f2814(0xafff)`，或按 `flag9b` 处理）。

---

## 5. 走不通 / 需注意的路径

1. **把 `0x441d1000..` 的 `0x040e/0x040f/0x0414/0x0415` 当成直接 C++ 函数表**：已证伪，它们是 16 字节分层子状态机转移项。
2. **找 `MovieAdj_SpreadDefectsOverSharedPixels` 的直接 BL 调用者**：全镜像为 `[]`，它唯一出现在表 `0x441bc7f0`。
3. **假设 `S_SHD_ONOFF` / `A_ZIT_TEMP_COMP` 不走 `0x437f1c8c`**：已澄清，两者都在 `0x441c60e0[145/149]` 走 `0x437f1c8c`，只是在 `0x4386ef8c` 返回 `0xa000` 不进 FSM。
