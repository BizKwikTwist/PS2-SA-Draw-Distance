#!/usr/bin/env python3
"""Build the PCSX2 .pnach for the GTA San Andreas PS2 (SLUS-20946) draw-distance patch.

Usage:  python3 tools/make_pnach.py [multiplier ...] > patches/SLUS-20946_drawdistance.pnach
Default multipliers: 1.25 1.5 1.75

The patch code is src/drawdistance.s, assembled once. Only one instruction depends on the
multiplier (`lui at, <upper 16 bits of the float>`), so the multiplier must be a float whose
lower 16 bits are zero (1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0 ... all qualify).
"""
import struct
import sys

CAVE = 0x00246800          # dead debug branch in the main loop (flag gp+0x1670 is never set)
RETURN = 0x002468B0        # where the original code continues
LOD_SCALE = 0x00666D1C     # LOD distance scale, 1.0 in the original game

# Encoded words of src/drawdistance.s; index 3 is the multiplier-dependent `lui`.
WORDS = [
    0x00000000,  # nop                    (was: lbu  v0,0x1670(gp))
    0x00000000,  # nop                    (was: beq  v0,zero,0x246890)
    0x00000000,  # nop
    None,        # lui   at,<mult>
    0x44810800,  # mtc1  at,f1
    0x3C010070,  # lui   at,0x70
    0xC42C7390,  # lwc1  f12,0x7390(at)   ; far clip from the time-of-day table (0x707390)
    0x8F84120C,  # lw    a0,0x120c(gp)    ; scene camera
    0x0C0CF766,  # jal   0x0033DD98       ; RwCameraSetFarClipPlane
    0x46016302,  # mul.s f12,f12,f1       ; (delay slot) far clip * mult
    0x8F82120C,  # lw    v0,0x120c(gp)
    0xC4420084,  # lwc1  f2,0x84(v0)      ; new far clip
    0x3C010070,  # lui   at,0x70
    0xC4237390,  # lwc1  f3,0x7390(at)    ; original far clip
    0x46031081,  # sub.s f2,f2,f3         ; how far the far clip moved
    0xC4207394,  # lwc1  f0,0x7394(at)    ; original fog start
    0x46020000,  # add.s f0,f0,f2         ; push fog start back by the same distance
    0x1000001A,  # b     0x002468B0
    0xE4400088,  # swc1  f0,0x88(v0)      ; (delay slot) camera fog plane
]


def float_bits(x: float) -> int:
    return struct.unpack("<I", struct.pack("<f", x))[0]


def section(mult: float) -> list[str]:
    bits = float_bits(mult)
    if bits & 0xFFFF:
        raise ValueError(f"{mult} needs more than 16 bits of precision; pick e.g. 1.25, 1.5, 2.0")
    words = list(WORDS)
    words[3] = 0x3C010000 | (bits >> 16)
    # sanity check: the branch must land back on the original code
    br_addr = CAVE + 4 * 17
    assert br_addr + 4 + 4 * (words[17] & 0xFFFF) == RETURN
    name = f"{mult:g}"
    lines = [
        f"[Draw distance x{name}]",
        "author=BizKwikTwist + Claude",
        f"description=Far clip and LOD distance x{name}. Fog keeps the game's normal thickness "
        "(fog start moves back by the same distance as the far clip). Reboot after turning off.",
    ]
    lines += [f"patch=1,EE,{CAVE + 4 * i:08X},word,{w:08X}" for i, w in enumerate(words)]
    lines.append(f"patch=1,EE,{LOD_SCALE:08X},word,{bits:08X}")
    return lines + [""]


def main() -> None:
    mults = [float(a) for a in sys.argv[1:]] or [1.25, 1.5, 1.75]
    out = [
        "gametitle=Grand Theft Auto - San Andreas (USA) (v3.00) [SLUS-20946]",
        "// Turn on only ONE section. Reboot the game after switching.",
        "",
    ]
    for m in mults:
        out += section(m)
    sys.stdout.write("\r\n".join(out))


if __name__ == "__main__":
    main()
