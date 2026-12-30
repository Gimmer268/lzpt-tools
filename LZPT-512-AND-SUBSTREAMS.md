# LZPT 的 512 字节对齐与 16×4096 子流：简明说明

English title: **LZPT layout constraints: 512-byte block alignment and
16×4096-byte LDEC substreams**

状态日期：2026-12-30

## 一句话结论

“512 对齐”解决的是压缩块在容器中的扇区位置；“16×4096 子流”解决的是
一个 64 KiB 页内部怎样交给硬件解压。**两层都满足才符合原厂布局。当前
`lzpt.py pack()` 只做对了外层，内层仍是单流，所以继续禁止刷机。**

## 两层结构

```text
TPZL 容器
├─ block table
│    每个 64 KiB 原始块：{ absolute_offset, compressed_size }
│    两项都必须 % 512 == 0                         ← 第一层
│
└─ 一个压缩块
     ├─ 子流 0  解压为 4096 字节
     ├─ 子流 1  解压为 4096 字节
     ├─ ...
     └─ 子流 15 解压为 4096 字节
     16 个子流拼成 65536 字节原始页                ← 第二层
     整个压缩块再补齐到 512 字节的整数倍
```

| 层 | 要求 | 对齐对象 |
|---|---|---|
| 外层容器 | 每块文件偏移、最终占用大小均为 512 的倍数 | NAND/LDEC 按扇区搬数据 |
| 内层流布局 | 每页 16 个独立流，每流恰好解出 4096 字节 | LDEC 按 4 KiB 子块解码 |

子流本身不需要各占整数个 512 字节扇区；只要求一个块中 16 个流拼完、
最终整块大小补齐到 512 的倍数。

## 实例一：为什么只做 512 对齐不够

`lzpt.py pack()` 目前把整页 64 KiB 编成一个流：

```python
chunk = deflate_lz77(raw_64k)   # 单流
chunk = pad_to_512(chunk)       # 外层对齐
```

可复现的合成实例：

```console
$ python -c "import lzpt, pathlib; pathlib.Path('one-page.lzpt').write_bytes(lzpt.pack(b'ABCD' * 16384))"
$ python tools/audit_substreams.py one-page.lzpt
blocks=1 block_size=65536 max_encoded=2560
stream_count_histogram {1: 1}
decoded_chunk_length_histogram {65536: 1}
stream_type_histogram {'0xf0': 1}
non_16x4096=1 examples=[(0, 1, [65536], 65536)]
$ python lzpt.py check one-page.lzpt
unaligned offsets : 0
unaligned sizes   : 0
verdict           : aligned (accepts)
```

这个例子同时证明：

- 外层 `512` 检查通过；
- 软件可以还原原始 65536 字节；
- 但内部只有 **1 个流，解出 65536 字节**，不符合硬件的 **16 个流，每流
  4096 字节**。

所以“软件 round-trip + 512 aligned”不是硬件兼容证明。

## 实例二：A7R2 原厂页实际长什么样

对原厂 A7R2 4.01 `nflasha15` 只读审计：

```console
$ python tools/audit_substreams.py nflasha15
blocks=2727 block_size=65536 max_encoded=66048
stream_count_histogram {16: 2727}
decoded_chunk_length_histogram {4096: 43632}
stream_type_histogram {'0xf': 5215, '0xf0': 38417}
non_16x4096=0 examples=[]
encoded_over_129sectors=0 examples=[]
```

含义：

- 2727/2727 页都有 16 个子流；
- 43,632/43,632 个子流全部解出 4096 字节；
- 38,417 个用 `0xF0` 压缩流，5,215 个用 `0x0F` 原样流；
- 最大编码页为 `66,048 = 129 × 512` 字节；
- 没有一个页突破 129 个扇区。

A7R2 四个官方 TPZL 容器合计 5,686/5,686 页全部符合该布局。

## 实例三：512 未对齐时硬件怎样拒读

早期损坏的 A7R2 重打包容器包含 418 块：

```text
offset % 512 : { 0: 127, 32: 291 }
size   % 512 : { 0: 416, 32: 1, 272: 1 }
```

失败块 273 的容器偏移是 `9,730,080`：

```text
9,730,080 % 512 = 32
```

底层 LDEC 要求读出偏移低 9 位为 0，于是日志出现：

```text
[LDEC WARN] Offset for lded_read should be 0, current = 32
[ERR] LDEC request error : -1
```

软件解码器不需要按扇区读取，所以同一个容器可能在 PC 上完整解出，却无法被
相机硬件读取。

## 正确构造一页的伪代码

```python
raw = page_64k                         # 65536 字节
parts = []

for i in range(0, 65536, 4096):
    piece = raw[i:i + 4096]
    # 每个 4 KiB 块独立选择压缩或 literal fallback
    parts.append(deflate_lz77(piece))

encoded = b"".join(parts)             # 必须是 16 个独立流
encoded += b"\0" * (-len(encoded) % 512)
assert len(encoded) <= 129 * 512
```

写块表时，下一块的 `absolute_offset` 也必须从 512 字节边界开始。

## 当前工具状态

| 工具/路径 | 状态 |
|---|---|
| `lzpt.py unpack/check` | 可解码并检查外层 512 对齐；检查通过不代表内部子流合格 |
| `lzpt.py pack()` | **隔离禁刷**：当前是整页单流，不符合 16×4096 布局 |
| `lzpt_inplace.py` | 只替换原流中的 literal 字节，保留原块表、大小、流数量和布局，不受重压缩问题影响 |
| `tools/audit_substreams.py` | 只读审计每页 stream 数、解压长度、类型和 129 扇区上限 |

`pack()` 的修复方向已经明确：把每个 64 KiB 页拆成 16 个独立 4096 字节输入，
分别选择 `0xF0`/`0x0F`，拼接后再做整块 512 补齐。修好软件布局后仍需完整
离线审计和独立恢复评估；在 A7R2 上刷写验证前，继续执行禁刷警告。

## 证据边界

- A7R2 四份官方镜像的 16×4096 结构是本地直接审计结果。
- “整页单流会在硬件上报 `-EIO`”来自独立 CXD90014/A6000 硬件报告。
- 我们尚未在 A7R2 上故意刷入单流包观察失败；也不需要用一台机体补这个负面
  实验。当前隔离是安全措施。

延伸材料：仓库根目录 `README.md`、`INVARIANTS.md` 与
`research/docs/external-scan-20261229.md`。
