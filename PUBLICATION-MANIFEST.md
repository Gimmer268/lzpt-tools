# Public handoff manifest

This repository intentionally publishes useful knowledge and reproducible
tools without device-private data.

## Included

- LZPT encoder/decoder/in-place tools and their invariants;
- the short LZPT layout brief and reproducible examples in
  [`LZPT-512-AND-SUBSTREAMS.md`](LZPT-512-AND-SUBSTREAMS.md);
- MULTI-terminal measurements and verification records;
- executive A7R2 research status;
- the evidence-backed [`SYSTEM-ARCHITECTURE.md`](SYSTEM-ARCHITECTURE.md)
  correction describing the Linux-hosted LIRO layer, `av-cam.bin` ORIL image
  and user-space pthread/OSAL split;
- [`CLAIMS.md`](CLAIMS.md), a confidence register that records withdrawn
  extrapolations and evidence boundaries;
- detailed research notes in `research/docs`;
- static/disassembly/emulation/PTP parsing tools in `research/tools`;
- the tested direct-JNI UIPC v0.7 source and APK in `probes/uipc`;
- hashes and addresses needed to reproduce analysis from a lawful firmware
  copy.

## Deliberately not included

- device-specific `Backup.bin`, calibration tables or extracted raw
  coordinates from a personal camera;
- full or partial NAND dumps and flashable firmware images;
- serial numbers, product codes and unredacted camera information;
- signing private keys and local build credentials;
- third-party service manuals, proprietary calibration software or other
  copyrighted source material;
- personal screenshots/log archives that have not been individually audited;
- obsolete experimental APK iterations.

The failed runtime-only adjustment probe is described in the notes because
the negative result is useful. It is not published as another build because
it cannot escape the camera sandbox reliably. The working UIPC probe replaces
it.

## Confidence and retraction policy

The status summary and research index separate measured behaviour, static
proof, hypotheses and retracted claims. Historical raw notes are preserved
for traceability; where they conflict, the corrections in
`research/docs/HANDOFF-主线进度与防幻觉-20261216.md` and
`research/docs/idle-ZIT第二槽分支修正与离线候选-20261227.md` take precedence.

