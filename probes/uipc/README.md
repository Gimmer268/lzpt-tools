# A7R2 UIPC Probe v0.7

This Android app demonstrates direct access from a PMCA app to the camera's
running adjustment service. It was built for the original Sony ILCE-7RM2
Android environment and must be reviewed before use on any other body.

## Why this exists

The earlier `adjstctl.elf` probe copied glibc and helper binaries out of the
APK at runtime. The camera app sandbox cannot write external storage or
`/cache`; its private files area provides under 1 MiB, while the extracted
runtime is about 3 MiB. That approach cannot start `adjstctl` and is retired.

This probe instead loads the camera's existing
`/system/lib/libosal_uipc.so`, allocates an OSAL message and sends it
synchronously to adjustment-service queue `0x000301d7`.

## Proved on the camera

Version 0.7 returned synchronized responses for two read-only requests:

```text
block 0x0404 / code 0x0001  G_CHK_CMP
block 0x0404 / code 0x0002  G_CHK_ERR_PRM
```

The request prefix used by `adjstctl` is:

```text
byte 0      01
byte 1      01
u16 @ 2     0001
u32 @ 4     payload length + 4 (zero here)
u16 @ 8     0040
u16 @ 24    block
u16 @ 26    code
```

`osal_snd_sync_msg()` writes the reply back into the same message buffer.
The captured `G_CHK_CMP` response begins:

```text
08 01 01 00 04 00 00 00 00 00 00 00 01 00 00 00
00 00 00 00 00 00 00 00 04 04 01 00 00 00 00 00
```

The app exposes only self-test and the two no-payload queries. It does not
issue calibration, SAVE, ZIT parameter or register writes.

## Release

[`release/A7R2-UIPC-Probe-v0.7.apk`](release/A7R2-UIPC-Probe-v0.7.apk)

SHA-256:
`9b848f7431d2e7a51ce2fa16d5cba35f79e0f9538cf7d9a6255f14738eb06a89`

Install only on a camera you can recover. The APK uses a PNG launcher icon:
Sony's launcher crashes on XML/vector launcher icons. PMCA installation
generally requires the camera's normal mass-storage/app-install mode. Power
cycle after installation.

## Build

Requirements are the historical Android SDK/NDK environment:

- Android SDK platform 28 and build-tools 30.0.3;
- NDK 16.1.4479499, `armeabi`, platform 10;
- JDK 18 for the host build tools.

Set `ANDROID_SDK_ROOT`, `JAVA_HOME`, and optionally `ANDROID_NDK_HOME`, then:

```powershell
.\build.ps1
```

The build script generates a local signing key if `uipc.keystore` is absent.
No private key is committed. The release APK is included only for exact
reproduction of the tested v0.7 artifact.

## Limits / next work

`nativeQueue()` allocates a fixed `0x140`-byte no-payload request and keeps at
most `0x800` reply bytes. Adjustment BLOG START/STOP may fit that form, but
READ `0x0490/0x4008` likely expects a larger buffer. Recover the protocol from
`adjstctl.elf --obfile` before adding it. Do not guess response sizes.

For live code-path observation, use the external SWD recovery work as a
starting point:
<https://github.com/PrintStructor/sony-cxd90014-swd-recovery>.

