# GTA San Andreas PS2: Draw Distance Patch

A PCSX2 patch that increases the draw distance of **Grand Theft Auto: San Andreas** on PlayStation 2 (**SLUS-20946**, USA v3.00), while keeping the game's original fog.

It was built by reverse engineering the game's executable with Ghidra: finding the code that sets the camera's far clip plane, the code that computes PS2 fog, and the level-of-detail (LOD) scale, and then writing a small MIPS patch that scales all three together.

| | Original | x1.25 | x1.5 | x1.75 |
|---|---|---|---|---|
| Far clip (how far the world is drawn) | 1.0 | 1.25 | 1.5 | 1.75 |
| LOD distance (how far detailed models stay) | 1.0 | 1.25 | 1.5 | 1.75 |
| Fog thickness | original | original | original | original |

## Features
- **One small patch.** 19 MIPS instructions placed in unused debug code inside the main game loop, plus one data value.
- **Keeps the fog looking right.** A plain far-clip increase thins the fog and makes it disappear at some camera angles. This patch moves the fog start by the same distance as the far clip, so the fog fade keeps its original length.
- **Applies everywhere in normal gameplay:** every time of day, every weather, zone overrides and the altitude cap.
- **Reproducible.** The patch source and a generator script are included, so you can build other multipliers.

## Status
| Version | Tested |
|---|---|
| x1.25 | Yes, PCSX2 2.8.2 |
| x1.5, x1.75 | Not yet tested in-game |

Known limitations:
- Cutscenes set their own far clip and aren't affected.
- Higher multipliers draw more and can lower the frame rate.
- At much higher values (around x4, not included here) the engine shows gaps in the terrain and depth flicker.

## Installation (PCSX2)
1. Boot the game once and find its CRC: **Tools -> Show Log**, on the line that mentions `SLUS-20946`.
2. Copy `patches/SLUS-20946_drawdistance.pnach` to PCSX2's `cheats` folder (on Windows: `Documents\PCSX2\cheats`), and rename it to `SLUS-20946_<CRC>.pnach`.
3. Right-click the game -> **Properties -> Cheats**, and tick **one** of the draw distance sections.
4. Restart the game. Turning a cheat off also needs a restart, because the patched code stays in memory, and save states keep it too.

This repository contains no game files. You need your own copy of the game.

## How it works
In brief, every frame the main loop does:
```
far = TimeCycle.farClip              // from the time-of-day / weather table
RwCameraSetFarClipPlane(camera, far)
camera->fogPlane = TimeCycle.fogStart
```
The patch changes that to:
```
newFar = far * MULT
RwCameraSetFarClipPlane(camera, newFar)
camera->fogPlane = fogStart + (newFar - far)
```
and sets the LOD scale to `MULT`.

The PS2 graphics code fades fog in from `fogPlane` to the far clip, so shifting both by the same distance keeps the fog's thickness. The full write-up, including how each address was found and how the fog problem was diagnosed, is in **[docs/TECHNICAL.md](docs/TECHNICAL.md)**.

## Building other multipliers
```
python3 tools/make_pnach.py 1.25 2.0 > my.pnach
```
The multiplier must be a float whose lower 16 bits are zero, because it is loaded with one `lui` instruction. 1.25, 1.5, 1.75, 2.0, 2.5 and 3.0 all work. The annotated assembly is in [`src/drawdistance.s`](src/drawdistance.s).

## Repository layout
```
patches/SLUS-20946_drawdistance.pnach   ready-to-use cheat file (x1.25, x1.5, x1.75)
src/drawdistance.s                      annotated MIPS source of the patch
tools/make_pnach.py                     generates the .pnach for any supported multiplier
docs/TECHNICAL.md                       reverse-engineering write-up and address reference
```

## Tools used
- [Ghidra 12.1.4](https://github.com/NationalSecurityAgency/ghidra) with the [Emotion Engine: Reloaded](https://github.com/chaoticgd/ghidra-emotionengine-reloaded) extension (PS2 R5900 support)
- [ghidra-bridge](https://github.com/Dryxio/ghidra-bridge) for exporting and querying decompiled functions
- LLVM `llvm-mc` / `llvm-objdump` for assembling and checking the patch
- PCSX2's built-in debugger for checking the patch while the game runs

## Credits
- BizKwikTwist: project, testing and research direction.
- Developed with Claude (Anthropic) as an AI pair programmer for analysis and patch writing.
- Rockstar Games for the original game. This project isn't affiliated with or endorsed by Rockstar Games or Take-Two Interactive.

## License
MIT, see [LICENSE](LICENSE). The license covers this repository's patch code, scripts and documentation only, not the game.
