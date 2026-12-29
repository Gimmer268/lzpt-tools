# A7R2 analysis tools

These scripts were used for the static and read-only work described in
[`../README.md`](../README.md). They do not contain Sony firmware or device
data. Supply your own legally obtained ILCE-7RM2 FW4.01 `av-cam.bin`.

```bash
python -m pip install -r research/tools/requirements.txt
export AVCAM_IMAGE=/path/to/av-cam.bin
```

For `rtti_vtables.py`, place the symbol dump beside the image or set
`AVCAM_RTTI`. The original study image links at `0x43541000` and has SHA-256
`a7ba80fca928a77c47d6b99c8f64660992d9f59f4a0852ead1d715aaa1e8b417`.
Addresses are version-specific; never assume they match another firmware.

## Utilities

| File | Purpose |
|---|---|
| `avcam_disasm.py` | Thumb/ARM disassembly with literal-pool values |
| `avcam_xrefs.py` | direct branch and aligned-word references |
| `avcam_pc_targets.py` | references computed by `ldr literal; add pc` |
| `avcam_offset_refs.py` | load/store instructions using a structure offset |
| `rtti_vtables.py` | map Itanium RTTI names to typeinfo/vtable references |
| `find_indirect_slot_calls.py` | find `ldr [object],slot; blx` patterns |
| `parse_sony_dpd.py` | decode/summarize/diff Sony `0x9209` property blobs |
| `emu_wrapper_mode_patch.py` | emulates the local `read_mode` selector only |
| `zit_output_matrix_emu.py` | executes the real 4×4 bank-matrix builder |
| `zit_row_pack_emu.py` | executes the real four-row packing routine |

Example:

```bash
python research/tools/avcam_disasm.py 0x4370f3d5 120 --thumb
python research/tools/avcam_xrefs.py 0x4370d8a8
python research/tools/parse_sony_dpd.py --diff before.bin half.bin released.bin
```

The two ZIT emulators execute firmware instructions with Unicorn only on
synthetic bank objects. They do not emulate the whole camera and do not prove
end-to-end hardware behaviour.

The eight-byte candidate checked by `emu_wrapper_mode_patch.py` has no
on-camera validation. The script checks only that the local selector changes
from 2 to 1; it is not a flashable fix.

