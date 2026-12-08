# Draw-distance patch for GTA San Andreas PS2, SLUS-20946 (USA v3.00)
#
# Placed at 0x00246800 in the main game loop (FUN_00246670), over a debug branch
# that only runs when the byte at gp+0x1670 is non-zero. Nothing in the game
# writes that byte, and no code jumps into the middle of the branch, so the
# space is free to reuse.
#
# Original behaviour (every frame):
#     far  = TimeCycle.farClip   (0x707390)
#     fog  = TimeCycle.fogStart  (0x707394)
#     RwCameraSetFarClipPlane(Scene.camera, far)
#     Scene.camera->fogPlane = fog
#
# Patched behaviour:
#     newFar = far * MULT
#     RwCameraSetFarClipPlane(Scene.camera, newFar)
#     Scene.camera->fogPlane = fog + (newFar - far)
#
# The PS2 fog fades in linearly from the fog plane to the far clip
# (see docs/TECHNICAL.md, FUN_00366770). Moving the fog plane by the same
# distance as the far clip keeps that fade the same length, so the fog keeps
# its original thickness instead of thinning out.
#
# MULT is set by the `lui` below: the upper 16 bits of the float
# (0x3FA0 = 1.25, 0x3FC0 = 1.5, 0x3FE0 = 1.75).
#
# Assemble with:  llvm-mc -triple=mipsel-unknown-linux -mcpu=mips3 -filetype=obj drawdistance.s
# tools/make_pnach.py contains the encoded words.

.set noreorder
.set noat

    nop                         # 246800  was: lbu  v0,0x1670(gp)
    nop                         # 246804  was: beq  v0,zero,0x246890
    nop                         # 246808
    lui   $1, 0x3fa0            # 24680C  at = MULT (1.25 shown)
    mtc1  $1, $f1               # 246810  f1 = MULT
    lui   $1, 0x70              # 246814
    lwc1  $f12, 0x7390($1)      # 246818  f12 = TimeCycle far clip
    lw    $4, 0x120c($28)       # 24681C  a0 = Scene.camera
    jal   0x0033dd98            # 246820  RwCameraSetFarClipPlane(a0, f12)
    mul.s $f12, $f12, $f1       # 246824  (delay slot) f12 = far * MULT
    lw    $2, 0x120c($28)       # 246828  v0 = Scene.camera
    lwc1  $f2, 0x84($2)         # 24682C  f2 = new far clip
    lui   $1, 0x70              # 246830
    lwc1  $f3, 0x7390($1)       # 246834  f3 = original far clip
    sub.s $f2, $f2, $f3         # 246838  f2 = how far the far clip moved
    lwc1  $f0, 0x7394($1)       # 24683C  f0 = original fog start
    add.s $f0, $f0, $f2         # 246840  f0 = fog start pushed back
    b     .+0x6c                # 246844  -> 0x2468B0, back to the original code
    swc1  $f0, 0x88($2)         # 246848  (delay slot) camera->fogPlane = f0

# Separately, the LOD distance scale at 0x00666D1C (1.0 in the original game,
# read by the camera update at 0x0021E068 and never written) is set to MULT.
