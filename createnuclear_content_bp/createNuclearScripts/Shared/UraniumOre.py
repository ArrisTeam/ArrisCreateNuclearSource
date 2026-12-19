# -*- coding: utf-8 -*-

ORES = ("createnuclear:uranium_ore", "createnuclear:deepslate_uranium_ore")
LIT = "createnuclear:lit"
LIGHT = 9
PARTICLE = "createnuclear:uranium_ore_dust"
COLOR = (57, 191, 82)
PARTICLE_OFFSET = 0.5625
ANIMATE_TRIGGER_RATE = 0.5
FACES = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))


def particlePos(blockPos, face, randoms):
    return tuple(blockPos[axis] + (0.5 + PARTICLE_OFFSET * face[axis] if face[axis] else randoms[axis])
                 for axis in range(3))
