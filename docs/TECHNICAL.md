# Technical write-up

How the draw-distance patch for GTA San Andreas PS2 (SLUS-20946, USA v3.00) was found and built.

## 1. Setup
- Extracted the boot executable named in the disc's `SYSTEM.CNF` (`SLUS_209.46`, a stripped MIPS R5900 ELF, 5.7 MB).
- Imported it into headless Ghidra 12.1.4 with the Emotion Engine: Reloaded extension, and ran auto-analysis (about 2 minutes).
- Exported all 9,908 functions with ghidra-bridge: decompiled C, disassembly and cross-references, as JSON.
- Searched the export with Python scripts. The executable has no symbols, so functions were identified from their behaviour, their call patterns, and their similarity to the well-documented PC version of the game.

Key constant: the global pointer `gp = 0x0066B870`. Much of the game's global data is accessed relative to it.

## 2. Finding the far clip
The camera's far clip is stored at offset `+0x84` of the RenderWare `RwCamera` struct. A search for small functions that store a float argument there turned up exactly one:

```
FUN_0033DD98  RwCameraSetFarClipPlane(camera, far)
  swc1 f12,0x84(s0)          ; camera->farPlane = far
  ...                        ; recompute the depth scale (+0x8C) and offset (+0x90)
```

It has five callers. The main loop (`FUN_00246670`) calls it every frame:

```
00246890  lui   at,0x70
00246894  lwc1  f12,0x7390(at)   ; far clip from the time cycle
00246898  jal   0x0033DD98
0024689C  _lw   a0,0x120C(gp)    ; Scene.camera
002468A8  lwc1  f0,0x7394(at)    ; fog start
002468AC  swc1  f0,0x88(v0)      ; camera->fogPlane
```

Working back from `0x707390`:
- `FUN_00278230` writes the current time-cycle settings to `0x707340`. The far clip is at `+0x50` (`0x707390`) and the fog start at `+0x54`.
- `FUN_00276970` builds the settings for one hour and weather from two tables of shorts at `0x7085F0` (far clip) and `0x708760` (fog start), each 8 time slots by 23 weather types.
- `FUN_00278290` blends neighbouring hours and weathers, and applies an altitude cap: the far clip is limited to 1000 above an altitude of 500.

No code in the executable writes either table, and the executable doesn't contain the name `timecyc.dat`. So the data is loaded by code in a module loaded from the disc.

## 3. Finding free space for the patch
The main loop contains a debug branch:
```
00246800  lbu  v0,0x1670(gp)
00246804  beq  v0,zero,0x00246890     ; normally skipped
```
- The flag at `gp+0x1670` starts at zero.
- The only two instructions that reference it, at `0x246800` and `0x5163F0`, only read it.
- No jump or branch anywhere targets an address inside `0x24680C`–`0x246888`.

So the branch never runs, and its 32 instructions can hold new code. The patch replaces the check with `nop`s and puts the new code in the freed space. The new code ends by jumping to `0x2468B0`, which skips the original far-clip and fog code.

## 4. LOD scale
In the camera update (`FUN_0021C7E0`):
```
0021E03C  lwc1  f1,-0x6570(gp)    ; field of view
0021E040  lui   v0,0x428C         ; 70.0
0021E04C  div.s f0,f0,f1          ; 70 / FOV
0021E068  lwc1  f2,-0x4B54(gp)    ; LOD scale (0x666D1C) = 1.0
0021E070  mul.s f0,f0,f2
0021E074  swc1  f0,0xF0(s1)       ; camera LOD multiplier
```
The value at `0x666D1C` is read here and never written: it's the PS2 equivalent of the PC version's draw-distance slider, with no menu. Patching it changes how far detailed models stay visible.

## 5. The fog problem
**The symptom:** the first version scaled the far clip and the fog start by the same factor. The fog flickered and disappeared at some camera angles. Leaving the fog start alone didn't help either.

**The cause:** the PS2 fog setup in RenderWare's per-frame camera code (`FUN_00366770`) computes:
```c
fogEnd   = customFogEndSet ? camera->farPlane : customFogEnd;   // gp+0x1170/0x1174
fogScale = -255.0 / (fogEnd - camera->fogPlane);
```
Fog fades in linearly from `fogPlane` to the far clip. Scaling the far clip stretches that fade over a longer distance, so the fog gets thinner everywhere. PS2 fog is also likely based on depth along the view direction rather than straight-line distance, which would explain why the thinning showed up at some camera angles more than others. That last part is inferred, not confirmed in the vector-unit code.

**The fix:** move the fog plane by exactly the distance the far clip moved:
```
fogPlane = fogStart + (far * MULT - far)
```
The fade keeps its original length, so the fog looks the same thickness as in the original game, just farther out. This was confirmed in-game at x1.25.

## 6. Verification
- The patch was assembled with `llvm-mc` and checked by disassembling it. The `jal` and the two loads come out identical to the game's original instructions, and the branch target was checked to be `0x2468B0`.
- In the PCSX2 debugger, all 19 words at `0x246800` matched the patch while the game was running.
- In-game comparison at the same location, time and weather, with and without the patch.

## Address reference
| Address | What |
|---|---|
| `0x0033DD98` | `RwCameraSetFarClipPlane` |
| `0x0033DCC8` | set near clip plane |
| `0x00246670` | main game loop |
| `0x00246800` | patch location (unused debug branch) |
| `0x002468B0` | where the patch jumps back to |
| `0x00276970` | build time-cycle settings for one hour and weather |
| `0x00278290` | time-cycle blending and altitude cap |
| `0x00707390` / `0x00707394` | current far clip / fog start |
| `0x007085F0` / `0x00708760` | far clip / fog start tables |
| `0x0021C7E0` | camera update |
| `0x00666D1C` | LOD scale |
| `0x00366770` | PS2 camera and fog setup |
| `gp` = `0x0066B870` | global pointer |
| `gp+0x120C` (`0x66CA7C`) | `Scene.camera` |
