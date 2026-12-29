# Firmware and platform archive

These notes record the earlier ILCE-7RM2 firmware-container, update-package,
updater, partition and diagnostic-light work. They are preserved because the
negative results and format invariants are reusable, but some status sections
were written before later recovery work.

Current corrections:

- the “official package” used throughout these notes is 4.01 content; labels
  4.02/4.05/4.06/4.07 in experimental recovery packages were FDAT version
  labels used for recovery, not newer Sony firmware;
- the repaired camera later completed a full 4.00-to-4.02-labelled recovery
  update and boots normally; see
  [`../A7R2-4.02完整恢复成功-20261216.md`](../A7R2-4.02完整恢复成功-20261216.md);
- claims that a modified repacked image had booted are **not** supported.
  One early repack failed because 291/418 block offsets violated the 512-byte
  invariant. Scratch tests and recovery packages do not establish general
  modified-firmware boot;
- the actual calibration/defect investigation and its later retractions are in
  the parent directory and `../../../A7R2-RESEARCH.md`.

No update package, flashable image, NAND dump or device-specific partition is
published here.

## Useful records

| File | Topic |
|---|---|
| `砖机根因-512对齐.md`, `512对齐-指令级证据.md` | why LZPT offsets/sizes must align to 512 bytes |
| `第二不变式-容器块表与官方一致-20260926.md` | why structure-preserving edits matter for interrupted writes |
| `证据-FDAT头与区域字段-20260926.md` | encrypted update-header fields and model/region comparison |
| `闪灯码与错误码-完整表-20260926.md` | diagnostic LED decoding and updater error catalogue |
| `NAND分区表-文件系统与挂载点-20260926.md` | partition offsets, sizes and roles |
| `NAND分区指纹表-4.05.md` | SHA-256 fingerprints of official-content partitions only |
| `updatershell备份-安全清单-20260926.md` | read/write distinction and backup cautions |
| `证据-uc_mkfs与init指令级-20260926.md` | formatter modes and boot-script evidence |
| `刷写安全审计与留后手-20260926.md` | long-form safety analysis; historical status sections are superseded |
| `录制时长限制-机制与安全做法.md`, `能改什么-风险分级.md` | platform modification boundaries |
| `A7R2固件解剖与前人工作.md`, `离线分析小结-20260926.md` | image anatomy and earlier prior-art survey |
