# GEMINI 回传：A7R2 调整服务响应字段与 ZIT handler 离线分析（2026-12-25）

> 严格只读离线分析。未访问相机、USB、升级器或任何写入接口；未修改现有文档、APK、固件或 Git 仓库。

## 0. 输入校验（SHA-256）

| 文件 | SHA-256 | 状态 |
|---|---|---|
| `work\nflasha15_unpacked_ext2\lib_libObj.so` | `3a2e917d7e95b8ef59140e195be3e797dd9d6356eaf677e6744caab12554b817` | 一致 |
| `work\nflasha15_unpacked_ext2\bin_adjstctl.elf` | `8551dd6c7e0700cbddd6f10e752e0afcb5952899b4332a89bda9b180c949971c` | 一致 |
| `work\uipc-probe\jni\probe.c` | `eb274b45cf41a8fbe2b948cda0908b2611231601aa53167043ba8fb65fbb357c` | 一致 |
| `outputs\sony-recipe-lab\adjstctl-abid-20261213.txt` | `7d2c0ff57d38ac51a43a33829a71f7a136df18ba342dc0b8b606caa69358765b` | 一致 |
| `work\a7r2fw\unpacked\firmware.tar_unpacked\0700_part_image\dev\nflasha3_unpacked_unpacked\av-cam.bin`（追加分析） | `a7ba80fca928a77c47d6b99c8f64660992d9f59f4a0852ead1d715aaa1e8b417` | 实际服务端所在二进制，加载基址 `0x43541000` |

## 1. 最关键的两项前置纠正（已由代码/原图证实）

### 1.1 服务端不在 `lib_libObj.so`，而在 `av-cam.bin`

**证据等级：已由代码证实**

- 在 `lib_libObj.so` 中，常量 `0x000301d7` 在代码段只出现 3 次（均在 literal pool）：
  - `0x0077e730`：被 `0x0077e6d0`（`G_RESET`，发 `0x0404/0x0000`）引用；
  - `0x0077e7d8`：被 `0x0077e734`（`G_CHK_CMP` 轮询客户端，发 `0x0404/0x0001`）引用；
  - `0x0077e850`：被 `0x0077e7dc`（发 `0x0404/0x0067`）引用。
- 三个函数均通过包装函数 `0x0077e65c` / `0x0077e698` / `0x0077e6a0` / `0x0077e680` 调用 PLT：
  - `PLT 0x0efab4 -> GOT 0x00fd9a14 -> osal_valloc_msg_wait`
  - `PLT 0x0ee558 -> GOT 0x00fd9360 -> osal_snd_sync_msg`
  - `PLT 0x0f0828 -> GOT 0x00fd9e5c -> osal_free_msg`
  - `PLT 0x0ec81c -> GOT 0x00fd8a14 -> memset`
- `lib_libObj.so` 的 `0x00b85e04..` 72 字节表是 **客户端命令查找表**。且其真实结构体布局为（修正“command_id_plus_1”旧误解）：
  ```c
  struct cmd_entry {
      uint16_t block;     // +0x00 (如 0x0404)
      uint16_t code;      // +0x02 (精确命令号，不需减 1)
      char     name[64];  // +0x04
      uint32_t osal_id;   // +0x44 (如 0x000301d7)
  }; // sizeof == 0x48 (72)
  ```
  交叉核对：
  - `0x00b85e48`: `0404 0000` + `"G_RESET"` + `000301d7`
  - `0x00b85e90`: `0404 0001` + `"G_CHK_CMP"` + `000301d7`
  - `0x00b85ed8`: `0404 0002` + `"G_CHK_ERR_PRM"` + `000301d7`
  - `0x00b85f20`: `0404 0003` + `"G_CHK_8BYTE_ERR_AND_PRM"` + `000301d7`
- 真正的 **`0x000301d7` 服务端分发表与 handler 位于 `av-cam.bin`**（源文件断言字符串 `0x43da6f94`: `"Senser/cam_main_adjust_cmd_if.cpp"`）。

### 1.2 `G_CHK_CMP` 原图 `u32 @ 12` 为 `0x00000001`，不是 `0x0100`

**证据等级：已由原图与代码双证实**

直接目视核对两张原图首行（offset `0x00..0x0f`）：

- 实机照片 `MVIMG_20261225_173736.jpg`（`G_CHK_CMP 0404/0001`）：
  ```text
  08 01 01 00 04 00 00 00 00 00 00 00 01 00 00 00
  00 00 00 00 00 00 00 00 04 04 01 00 00 00 00 00
  ```
  offset `0x0c..0x0f` 明确是 `01 00 00 00`（小端 `0x00000001`），而非任务书误抄的 `00 01 00 00`（`0x0100`）。
- 实机照片 `MVIMG_20261225_173750.jpg`（`G_CHK_ERR_PRM 0404/0002`）：
  ```text
  08 01 01 00 04 00 00 00 00 00 00 00 30 01 00 00
  00 00 00 00 ...
  ```
  offset `0x0c..0x0f` 是 `30 01 00 00`（小端 `0x00000130` = 304 字节）。

---

## 2. 主任务逐题解答

### Q1. 分发表到 handler 的解析路径是什么？

**证据等级：已由代码证实**

在 `av-cam.bin`（`BASE = 0x43541000`，`VA = file_off + 0x43541000`）中：

1. **主分发函数**：`0x437f2330`（file `0x2b1330`），其 Thumb 函数指针 `0x437f2331` 登记在 `0x44201700`。
   - `r4 = r0`（传入的 `0x140` 字节同步消息缓冲）。
   - `r5 = 0x441fb350`（GOT 基址：`0x437f236c: ldr r5, [pc, #0x2b0]; add r5, pc`）。
   - `0x437f23d6..0x437f23dc`：检查 `byte [r4+0x1a]` 是否为 `0xfe`/`0xff`；若不是（`G_CHK_CMP=0x01`、`G_CHK_ERR_PRM=0x02` 等），跳至 `0x437f2446`。
   - `0x437f24b0..0x437f24b6`：读取 `[GOT+0x4434]` = `0x44033290` 处的字节 `[+0x9b]`（调试/分支标志）。
   - `0x437f24bc..0x437f24e2`（常规路径）及 `0x437f2504..0x437f259c`（按 `[r4+0x18]` block 分支）：
     - `block == 0x450..0x4d0` 各自选用 `GOT` 中对应的 2 元指针数组（下标为 `mode = *(uint8_t*)0x4415ce18`，取值为 `0` 或 `1`）。
     - **default 分支（含 `block = 0x0404`）**：`GOT[0x01dc] = 0x441c5828`：
       - `mode = 0`（空闲）：表 `0x441c60e0`
       - `mode = 1`（忙/运行中）：表 `0x441c58b8`
     - `block = 0x0480`：`GOT[0x8550] = 0x441c5818`：
       - `mode = 0`：表 `0x441c5848`
       - `mode = 1`：表 `0x441c6858`
   - 每张表为 8 字节项 `{ uint16_t code; uint16_t pad; uint32_t fn_ptr; }`，线性匹配 `code == [r4+0x1a]`，遇 `code == 0xff` 终止，命中后 `0x437f25be: mov r0, r4; blx r3`。

2. **`0x0404` 表中目标命令的精确入口（`mode 0` 与 `mode 1` 相同）**：
   - `0x0404/0x0001 G_CHK_CMP`（表项 `[214]`，`0x441c6794` / `0x441c5f6c`）：handler = **`0x437f17c5`**（Thumb **`0x437f17c4`**，file `0x2b07c4`）
   - `0x0404/0x0002 G_CHK_ERR_PRM`（表项 `[215]`，`0x441c679c` / `0x441c5f74`）：handler = **`0x437f15f5`**（Thumb **`0x437f15f4`**，file `0x2b05f4`）
   - `0x0404/0x0003 G_CHK_8BYTE_ERR_AND_PRM`（表项 `[216]`，`0x441c67a4` / `0x441c5f7c`）：**与 `G_CHK_ERR_PRM` 共用同一 handler `0x437f15f4`**！

### Q2. 实机字节各字段由谁写入、语义是什么？

**证据等级：已由代码证实**

| 偏移 | `G_CHK_CMP` 实机 | `G_CHK_ERR_PRM` 实机 | 写入者（`av-cam.bin`） | 语义 |
|---|---:|---:|---|---|
| `byte 0` | `0x08` | `0x08` | `0x437f17cc` / `0x437f1600`: `strb r2, [r0]` (`r2=8`) | 响应类型/方向标志（服务端回写固定为 `0x08`，与请求 `0x01` 相对） |
| `byte 1` | `0x01` | `0x01` | `CMP`: `0x437f1802/1808` 显式写 `1`；`ERR_PRM`: **未改写**（保留请求 `0x01`） | 结果标志（`0x01` = 正常；对照忙拒绝桩 `0x43b9f8ca` 写 `0x88 = 0x08 | 0x80`） |
| `u16 @ 2` | `0x0001` | `0x0001` | `0x437f17c8/17d4`、`0x437f15fc/1606`: 读回写自身 | 原样保留请求 `u16 @ 2`（事务/消息序号） |
| `u32 @ 4` | `0x00000004` | `0x00000004` | **两个 handler 均未改写** | **请求残留值**（由 `probe.c` `put_u32(p+4, 4)` 写入） |
| `u32 @ 8`（含 `u16 @ 8`） | `0x00000000` | `0x00000000` | `0x437f17d0` / `0x437f1604`: `str r1/r5, [r0, #8]` (`0`) | 响应清零字段（覆盖了请求的 `u16 @ 8 = 0x0040`） |
| **`u32 @ 12`** | **`0x00000001`** | **`0x00000130`** | `CMP`: `0x437f17da: str r5, [r0, #0xc]` (`r5=1`)；`ERR_PRM`: `0x437f1608/160c: mov.w r3, #0x130; str r3, [r0, #0xc]` | **响应 payload 字节长度**（`CMP`=1 字节，`ERR_PRM`=304 字节=`4 + 0x12c`，`S_ZIT_SET_PARAM`=4 字节，`G_RESET`/入队=0 字节） |
| `0x10..` | `byte[0x10] = 0x00` | `0x130` 字节全 `0` | `CMP`: `0x437f1804/180a` 写 `*(uint8_t*)0x4415ce18`（`0`=空闲/完成，`1`=忙）；`ERR_PRM`: 从 `0x440322dc` 拷贝 `4 + 0x12c = 0x130` 字节 | payload 本体 |

交叉验证——`lib_libObj.so` 自己的 `G_CHK_CMP` 客户端（`0x0077e79c..0x0077e7ae`）完全按此布局校验：

```armasm
0x0077e79c: ldrh  r3, [r4]         ; u16 @ 0 必须 == 0x0108 (字节 08 01)
0x0077e79e: cmp.w r3, #0x108
0x0077e7a2: bne   #0x77e7b0
0x0077e7a4: ldr   r3, [r4, #0xc]   ; u32 @ 12 必须 == 1 (payload 长度 1 字节)
0x0077e7a6: cmp   r3, #1
0x0077e7a8: bne   #0x77e7b0
0x0077e7aa: ldrb  r2, [r4, #0x10]  ; byte @ 16 必须 == 预期状态 (0=完成)
0x0077e7ac: cmp   r2, r6
0x0077e7ae: beq   #0x77e7ba
```

### Q3. `G_CHK_CMP` 的 offset 24–27 是回显、固定标识还是响应字段？

**证据等级：已由代码证实**

`G_CHK_CMP`（`0x437f17c4..0x437f183e`）**根本没有读写 `r0 + 0x18..0x1b`**。它只写了：

- `r0 + 0x00` (`0x08`)
- `r0 + 0x01` (`0x01`)
- `r0 + 0x02..0x03`（原值写回）
- `r0 + 0x08..0x0b` (`0x00000000`)
- `r0 + 0x0c..0x0f` (`0x00000001`)
- `r0 + 0x10`（`0` 或 `1`）

因此实机中 `G_CHK_CMP` 的 offset `0x18..0x1b = 04 04 01 00` 是 **请求缓冲区未被覆盖的残留字节**，不是 handler 主动回写或输出的字段。

### Q4. 为什么 `G_CHK_ERR_PRM` 把 offset 24 清零？

**证据等级：已由代码证实**

`G_CHK_ERR_PRM`（`0x437f15f4`）在 `0x437f1612..0x437f161a` 执行：

```armasm
0x437f160e: mov.w r2, #0x12c
0x437f1612: ldr   r3, [r1], #4      ; r1 = g_err_buf = 0x440322dc
0x437f1616: str   r3, [r0, #0x10]   ; 拷贝前 4 字节到 msg + 0x10
0x437f1618: adds  r0, #0x14
0x437f161a: blx   #0x43a5eb80       ; memcpy(msg + 0x14, g_err_buf + 4, 0x12c)
```

该拷贝覆盖了 `msg + 0x10 .. msg + 0x13f` 共 `0x130`（304）字节，**顺带把位于 `msg + 0x18..0x1b` 的原请求 `block/code` 覆盖成了 `g_err_buf + 0x08..0x0b`**。当前无错误时 `g_err_buf` 全零，因此实机 offset 24–27 呈现 `00 00 00 00`。

### Q5. 两个 handler 返回路径是否一致？`u32 @ 12` 是什么？

**证据等级：已由代码证实**

- 两者均为同步原地回写同一 `msg` 缓冲区，最后都执行 `mov r0, #0; pop {...}` 返回 `0`（外层无额外修改）。
- `u32 @ 12` **不是状态枚举、错误位或参数值**，而是 **payload 字节长度**（已由 `G_CHK_CMP` 写 `1` + 写 `msg[0x10]`、`G_CHK_ERR_PRM` 写 `0x130` + 拷贝 `4 + 0x12c` 字节、`S_ZIT_SET_PARAM` 写 `4` + 写 `msg[0x10..0x13]`、`G_RESET` 写 `0` 以及 `lib_libObj.so` 校验代码共同证实）。
- `G_CHK_ERR_PRM` 与 `G_CHK_8BYTE_ERR_AND_PRM` 完全共用 `0x437f15f4`；代码中没有发现对 `0x0404/0x0002` 与 `0x0404/0x0003` 的任何分支区分。

---

## 3. 关键反汇编摘录（`av-cam.bin`）

### 3.1 `G_CHK_CMP` (`0x437f17c4..0x437f180a`)

```armasm
0x437f17c6: movs  r2, #8
0x437f17c8: ldrh  r3, [r0, #2]
0x437f17ca: movs  r1, #0
0x437f17cc: strb  r2, [r0]          ; msg[0] = 0x08
0x437f17d0: str   r1, [r0, #8]      ; u32@8 = 0
0x437f17d4: strh  r3, [r0, #2]      ; 保留 u16@2
0x437f17d6: movs  r5, #1
0x437f17da: str   r5, [r0, #0xc]    ; u32@12 = 1 (payload length)
0x437f17de: ldr   r6, [pc, #0x60]   ; -> 0x4415ce18 (busy flag)
...
0x437f17fe: ldrb  r3, [r6]
0x437f1800: cbnz  r3, #0x437f1808
0x437f1802: strb  r5, [r4, #1]      ; msg[1] = 1
0x437f1804: strb  r3, [r4, #0x10]   ; msg[0x10] = 0 (idle/complete)
0x437f1806: b     #0x437f180c
0x437f1808: strb  r5, [r4, #1]      ; msg[1] = 1
0x437f180a: strb  r5, [r4, #0x10]   ; msg[0x10] = 1 (busy)
```

### 3.2 `G_CHK_ERR_PRM` / `G_CHK_8BYTE_ERR_AND_PRM` (`0x437f15f4..0x437f161a`)

```armasm
0x437f15f6: movs  r2, #8
0x437f15f8: ldr   r4, [pc, #0x70]   ; -> 0x440322dc (g_err_buf)
0x437f15fa: movs  r5, #0
0x437f15fc: ldrh  r3, [r0, #2]
0x437f1600: strb  r2, [r0]          ; msg[0] = 0x08
0x437f1604: str   r5, [r0, #8]      ; u32@8 = 0
0x437f1606: strh  r3, [r0, #2]      ; 保留 u16@2
0x437f1608: mov.w r3, #0x130
0x437f160c: str   r3, [r0, #0xc]    ; u32@12 = 0x130 (304 bytes)
0x437f160e: mov.w r2, #0x12c
0x437f1612: ldr   r3, [r1], #4
0x437f1616: str   r3, [r0, #0x10]   ; 拷贝 g_err_buf[0..3]
0x437f1618: adds  r0, #0x14
0x437f161a: blx   #0x43a5eb80       ; memcpy(msg+0x14, g_err_buf+4, 0x12c)
```

---

## 4. 可选延伸：ZIT 相关命令在 `av-cam.bin` 分发表中的位置

**证据等级：已由代码证实（仅分发层；异步 worker 内部逻辑未展开）**

| 命令 | `block/code` | mode 0 handler（空闲） | mode 1 handler（忙） | 关键观察 |
|---|---|---|---|---|
| `A_ZIT_READY` | `0x0404/0x003a` | `0x437f1c8c` | `0x43b9f8d6`（拒收桩） | 通用异步入队 |
| `A_ZIT_MOVIE` | `0x0480/0x0001` | `0x437f1c8c` | `0x43b9f8d6`（拒收桩） | 通用异步入队 |
| `A_ZIT_MASSIVE` | `0x0480/0x0003` | `0x437f1c8c` | `0x43b9f8d6`（拒收桩） | 通用异步入队 |
| `S_ZIT_SET_PARAM` | `0x0404/0x00e8` | `0x43b9fc12` | `0x43b9fc12` | 同步执行，不受忙标志拦截 |

- **通用异步入队 `0x437f1c8c`**：
  - 将完整 `0x140` 字节请求消息 `memcpy` 到工作缓冲 `0x44032450`。
  - 读取 `[0x44033290 + 0x89]`（特殊模式标志）；非 `1` 时置位三个忙标志（含 `0x4415ce18`）。
  - 调用 `0x4386f080(0x44032450)` 唤醒后台任务。
  - 立即返回同步 ACK：`msg[0]=8, msg[1]=1, u32@8=0, u32@12=0`。
- **忙拒绝桩 `0x43b9f8d6 -> 0x43b9f8b2`**：
  - 返回 `msg[0]=8, msg[1]=0x88, u32@8=0, u32@12=0`。
- **`S_ZIT_SET_PARAM` `0x43b9fc12`**：
  - 从请求 `msg+0x1c`, `msg+0x20`, `msg+0x24` 读取 3 个 `u32` 参数 `(r0, r1, r2)`。
  - 调用 `0x43720cb4(r0, r1, r2)`：校验 `r1 <= 3`（否则返回 `-1`）；`r0 == 0` 时调用 `0x43720898(r1)`，`r0 != 0` 时调用 `0x43720858(r1, r2)`。
  - 将返回值写入 `msg+0x10..0x13`，设 `msg[0]=8, msg[1]=1, u32@8=0, u32@12=4`。
- **未证实部分**：`0x4386f080` 唤醒后的后台工作线程内部针对 `A_ZIT_READY` / `A_ZIT_MOVIE` / `A_ZIT_MASSIVE` 的参数结构、读写对象及特殊模式检查尚未继续展开；本报告不做推测。

---

## 5. 已排除的死路（供主机侧避免重复劳动）

1. **在 `lib_libObj.so` 里找 `0x000301d7` 响应写入代码**：走不通，`lib_libObj.so` 只是客户端，全文件只有 3 处代码引用 `0x000301d7`，全部是 `osal_snd_sync_msg` 发送侧。
2. **把 `lib_libObj.so` 72 字节表里的 `code` 当成 `command_id + 1`**：已证伪，表结构实际是 `u16 block; u16 code; char name[64]; u32 osal_id;`，`code` 与 `adjstctl --abid` 一致。
3. **继续按 `CMP` 的 `u32 @ 12 == 0x0100` 找状态枚举**：已证伪，原图实为 `01 00 00 00`（`0x00000001`），含义是 payload 长度 1 字节。
