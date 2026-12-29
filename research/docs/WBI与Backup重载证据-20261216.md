# WBI 暖启动与 Backup 重载：离线及互联网证据

## 一、A7R2 离线固件证据（直接证据）

`firmware.tar_unpacked/0800_appli/setting/kemco.txt`：

```text
warm.mode=2
warm.tmo=50000
warm.resume_drop=0
warm.boot_drop=0
warm.ignore_drop=1
wbimem=0x1000@0x80021000
wbimem=0xE5000@0x82D90000
...共 10 个 wbimem 区间...
cmpr.mem=0x8000@0x9A000000
warm.mem_dst=0xC00000@0x9B000000
warm.mem_work=0x600000@0x9C000000
```

这说明普通启动默认不 drop WBI，而是保留并恢复指定内存区。WBI 位于
`nflasha5`，大小 60 MiB、活跃数据 51,561,824 字节。

官方更新脚本 `updater.img_unpacked/bin/us_mkfs.sh` 的顺序是：

```text
uc_mkfs.elf ...
ud_keep_backup.elf -s
ud_wbi_drop.elf partinf.conf
```

`endupdate.sh` 在更新 Backup 后还会执行 `ud_keep_backup` 并擦除
MPR。也就是说，官方的“换校准/固件”流程不仅改 Backup，还显式丢弃
WBI 旧快照。我们通过 `BKWR` 直接修改 `/setting/Backup.bin` 后只做
`reboot -f`，没有经过 `ud_wbi_drop.elf`，两者不是同一条更新路径。

A7R2 的 `nflasha5` 中没有找到 `00bc/0132` 属性的明文前缀，说明 WBI
并非简单原样保存 Backup 字节；它仍可能以压缩段、转换结果或 imaging
CPU 内存形式缓存。

## 二、公开互联网的同平台旁证（类比证据）

以下均不是 A7R2，而是其他 BIONZ X 机型的公开案例：

1. ZV-E10 issue #85  
   https://github.com/nolan2628/ZVE10-Plugin/issues/85  
   记录者称修改 `/setting/kemco.txt` 后，`/proc/cmdline` 仍保持
   `warm.mode=2 ... warm.boot_drop=0 warm.ignore_drop=1`，相机每次从
   WBI 快照恢复，导致配置修改不生效；同时明确未执行 `ud_wbi_drop`。
2. Prism Research issue #1259  
   https://github.com/AlphaPrism-dev/prism-research/issues/1259  
   记录者称在 ZV-1 上观察到普通开关机以及重新插电池后
   WARMBOOT/WBI 恢复，并询问 AV/ISP 镜像何时重新加载、哪些 RAM
   区被 WBI 保存恢复。
3. ZV-E10 Custom LUT issue #13  
   https://github.com/dino2048/ZV-E10-Custom-LUT/issues/13  
   有 `wbi-status=valid`、`ssboot=state=snapshot` 已存在但普通 preload
   不生效的案例；日志中是否出现 WARMBOOT 不能单凭文本判断。

这些案例证明“WBI 快照优先于配置文件、断电重插仍恢复”在索尼新品
上真实存在，但只能作为 A7R2 的机制旁证。

在 GitHub 公开搜索中没有找到直接写明 A7R2 的 ZIT/Backup 重载或
WBI drop 证据。因此 A7R2 的因果关系仍应通过下述只读测试闭合：

- 在正常开机状态下读取 `/proc/cmdline`，确认实际 `warm.mode`、
  `warm.boot_drop`、`warm.ignore_drop` 和 `wbimem`；
- 若修改的是运行时才会重载的已知属性，比较一次 `reboot -f` 与真正
  battery pull 后行为；
- 不直接调用 `ud_wbi_drop` 或写 `nflasha5`，它属于 boot-critical 分区。

## 三、当前判断

“Backup 已改且回读正确，但普通取景几乎不变”仍有两个并列解释：

1. 当前普通取景不消费这些属性/行；
2. 属性虽被文件系统接受，但 imaging 运行态仍由 WBI/常驻服务缓存，
   必须走官方重载或丢弃 WBI。

目前证据不足以二选一。最安全的新增观测是正常系统的 `cmdline` 和
通过已有只读诊断入口取得实际运行行键，而不是继续写坐标或清 WBI。
