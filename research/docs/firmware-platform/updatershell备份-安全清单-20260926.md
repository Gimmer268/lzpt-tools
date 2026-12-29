# 用 updatershell 备份之前：它到底会动什么（安全清单）

日期：2026-09-26
对象：`固件实验\updatershell_ILCE-7RM2.dat`（13,312 字节）+
`9_updatershell_backup_NAND.cmd` → `pmca-console updatershell -f <该文件>`

---

## 0. 结论（三句话）

1. **这个包不含任何固件**：`firmwareSize = 0`，解开后的文件系统里**只有一个文件**
   ——`/bodylib/libupdaterbody.so`（20,707 字节，sha256 `dff9ccc0…`）。
2. **它不会跑官方那套收尾脚本**：替身升级器里搜不到 `startupdate` / `endupdate` /
   `/tmp_updater` / `bodyfs` / `config.xml` / `us_mkfs` / `pformat` / `ud_lerase` /
   `ud_fsys_format` / `Backup.bin` 任何一个（官方那 106 KB 的升级器本体里
   `startupdate`/`endupdate` 各有一处）。也就是说：**不会擦 MPR、不会格用户存储、
   不会被包里的工厂 `Backup.bin` 覆盖**。
3. **但它给了你写的能力**：shell 里既有读命令也有写命令。
   **"非破坏性"只在你只用读命令时才成立。** 下面的清单就是为此写的。

---

## 1. 上游对这台机器的支持是明确的（不是我们猜的）

PMCA 官网那张兼容表的判定逻辑（页面内联脚本）是：

```js
var updatershellKeys = ['CXD4105','MB8AC102','CXD4115','CXD4115_ilc',
                        'CXD4120','CXD4132','CXD90014'];
// Updatershell Support = 该机型有 model 且 arch(+可选 key) 在这个数组里
```

而兼容表的数据源就是 `raw.githubusercontent.com/ma1co/fwtool.py/master/devices.yml`，
我们本地那份**与上游逐字节相同**（sha256 `6bdcf3b5d5c6ca2d…`，7,683 字节），其中：

```yaml
ILCE-7RM2:
  arch: CXD90014        # <- 在 updatershellKeys 里
  model: 0x51030034     # <- 有 model
  apps: '2.14'
```

→ **上游把 ILCE-7RM2 明确标为支持 updatershell。**
（这仍不等于"你这台机器上一定成功"——但已经从"我们推断"升级成"上游列在支持表里"。）

顺带两条边界：

- 页面里 Serviceshell 那一列是**无条件打勾**的（服务模式兼容性最好，但 Windows 上要装
  Zadig 定制驱动）。→ 这是**第二条 dump 路线**，可作为 updatershell 不行时的备选。
- `ILCE-7RM3 / 7RM4 / 9 / 7M3 / 6400 / 6600 …` 的 arch 是 **CXD90045**，PMCA README 写明
  "CXD90045/CXD90057 的固件有签名、不兼容"。→ **R2 是这条产品线上最后一代"未签名"的机器**，
  我们做的这些事在 7RM3 及以后就不成立了。
  另外我们解出的 FDAT 头 `model = 0x51030034` 与上游 devices.yml **完全一致**，
  这也是对我们自己解析器的一次独立交叉验证。

---

## 2. PMCA shell 命令清单（哪些是读、哪些是写）

来自 PMCA 源码 `pmca/platform/__init__.py` 与 `pmca/shell/__init__.py` 的命令注册表：

> 命令语法更正（2026-09-26）：`r` / `w` / `patch` / `s` / `lock` / `unlock` 并不是顶层命令，
> 它们是 **`bk` 组的子命令**，必须写成 `bk r <ID>`、`bk w <ID> <DATA>` 这样。
> （早期版本这张表写成了顶层命令，是错的——上游源码里它们是 `bk.addCommand(...)`。）

| 命令（正确写法） | 作用 | 性质 |
|---|---|---|
| `help` | 打印帮助 | 读 |
| `info` | 打印设备信息（**注意：输出含产品码/序列号，别把原始输出外发**） | 读 |
| **`bk r <ID>`** | 读 backup 属性 | **读** |
| `pull <文件> [目录]` | 把设备上的文件拷到电脑 | **读**（设备→PC） |
| `bootloader [目录]` | **dump boot loader** | **读** |
| `bootrom [目录]` | **dump boot rom** | **读** |
| `exit` | 退出（相机重启回正常模式） | — |
| `shell` | 起一个交互式 Linux shell | **能力最强，等于拿 root**（只读用法也要自己保证） |
| `push <文件> <目标>` | 电脑→设备 拷文件 | **写** |
| `bk w <ID> <DATA>` | 写 backup 属性 | **写** |
| `bk patch <ID> <DATA>` | 用"打补丁"的方式写 backup 属性 | **写** |
| `bk s` | **把 backup 数据同步到磁盘** | **写（提交）** |
| `bk lock` / `bk unlock` | 开关 backup 保护 | **写** |
| `tweak` | 改相机设置（PMCA 的"解锁 30 分钟"之类就走这条） | **写** |
| `install <APK>` | 装 Android 应用 | **写** |

**备份原则：只用 `info` / `bk r` / `pull` / `bootloader` / `bootrom`，然后 `exit`。**
不要敲 `push` / `bk w` / `bk patch` / `bk s` / `bk lock` / `bk unlock` / `tweak` / `install`。

> 注意 `s`（sync）特别容易被误用：它本身只是"把已经改过的 backup 数据写回磁盘"，
> 单独敲它一般什么都不提交；但如果你之前敲过 `w`/`patch`/`tweak`，`s` 就是把那些改动
> 真正落盘的那一步。

---

## 3. dump 到底往哪写 —— 先算一下空间（**这一节修正了本文件早期版本的一个错误**）

早期版本写的是"落点优先用 `/tmp` 或卡"。**那是错的**：算一下就知道了——

```
整片逻辑长度        438.8 MiB   (460,062,720 字节)
/tmp      nflasha10  10.0 MiB   <- 连一个 nflasha5(60 MiB) 都装不下
/log      nflasha11   6.0 MiB
/setting  nflasha2   13.0 MiB
/android/data        99.8 MiB
全部可写 vfat 加一起 155.8 MiB   <- 仍然装不下整片
必须优先拿到的五个分区合计  83.5 MiB
```

（另外早期版本把 `/mnt` 说成"卡的挂载点"也不严谨：`common.src` 里确实写着
`MS_MOUNT_POINT=/mnt`，但 `us_crc32sum_appli.sh` 自己也会把 `/dev/nflasha1` 挂到 `/mnt`
——它是个**通用挂载点**，不能假定那里一定是卡。）

所以按下面这个顺序试，**从"根本不需要设备侧空间"的办法开始**：

### 方案 A（首选）：直接流到电脑，不经设备上的文件

PMCA 的 `pull` 走的是 `readFile`，而那个替身升级器**导入了 `sendfile`**
（见 §4 的依据），所以很可能**能直接读设备节点**：

```
pull /dev/nflasha3 .          # 试着直接把分区流到电脑当前目录
pull /dev/nflasha7 .
pull /dev/nflasha1 .
pull /dev/nflasha2 .
pull /dev/nflasha5 .
```

判据很简单：**收到的文件大小**必须等于该分区大小（nflasha3 = 20,971,520 等，
见 `NAND分区指纹表-4.05.md`）。大了小了都说明这条路不对，换方案 B。
另外工具自带 `bootloader <目录>` / `bootrom <目录>` 两个命令，是上游写的
"dump boot loader / boot rom"，这两个直接就能用。

### 方案 B（备选）：进 Linux shell，分块 dd 到 `/tmp`，再 `pull` 回来

只在方案 A 不吃设备节点时用。**块大小必须 ≤ 8 MiB**（`/tmp` 只有 10 MiB）：

```
shell                                  # 进入设备上的 Linux shell
dd if=/dev/nflasha3 of=/tmp/c.bin bs=1M skip=0 count=8
exit                                   # 回到 PMCA shell
pull /tmp/c.bin .
```

然后 `skip=8/16/24…` 继续，直到凑满该分区大小；`/tmp/c.bin` 每拉走一块
就会被下一块覆盖，所以设备侧永远只占 8 MiB。要凑满五个分区大约 20 多轮
（nflasha5 60 MiB = 8 轮，nflasha3 20 MiB = 3 轮，其余 1–2 轮）。

### 方案 C（兜底）：如果发现卡被挂上了

在 Linux shell 里先 `mount` / `df` 看一眼有没有可写的大空间（卡、`/android/data`）。
有的话就**一条 dd 写到底**，省掉所有分块：

```
dd if=/dev/nflasha of=/<那个可写目录>/fulldump.bin bs=1M
```

（`/dev/nflasha` 是整片逻辑设备，438.8 MiB。）

**纪律不变**：只从 flash 读，不往 `/setting`、`/system`、`/usr` 写任何东西。

### 拿回来之后：必须校验（这一步不能省）

```
10_check_dump.cmd         （= dump_check.py + nand_fingerprints_405.json）
```

判据：前 4 字节 `8246`、长度 ≥ 460,062,720、nflasha3/5/7/15/16 的 sha256 与官方一致。
分块拼起来的整片 dump，用
`dump_check.py --dump <拼好的文件>` 一次判完；单个分区文件则用 `--part`。

> 之所以强调：**一份没校验的 dump 比没有更危险**——它会在"救砖/诊断"时给出错误结论。
> 宁可多跑一遍。

---

## 4. 这份分析的依据（都能自己复现）

```powershell
# 1) 包结构：48 字节头 + PMCA 负载；firmwareSize 必须为 0；cramfs 里只有 libupdaterbody.so
<python> work\build_updatershell.py ILCE-7RM2 CXD90014 <输出>
         # 该脚本会打印 firmwareSize / cramfs 内容 / 头 CRC / sha256

# 2) 把替身升级器导出并检查它有没有官方收尾脚本的痕迹
         # 已导出：work\updatershell_libupdaterbody.so （20,707 字节）
<python> -c "d=open(r'work\updatershell_libupdaterbody.so','rb').read(); print(len(d)); print([k for k in (b'startupdate',b'endupdate',b'bodyfs',b'/tmp_updater') if k in d])"

# 3) 上游命令表
<python> work\pmca_shell_commands.py

# 4) 与上游 devices.yml 对齐（本地那份应与 master 逐字节相同）
```
