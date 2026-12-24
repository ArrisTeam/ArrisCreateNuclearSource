# -*- coding: utf-8 -*-

import math

ORES = ("createnuclear:uranium_ore", "createnuclear:deepslate_uranium_ore")
LIT = "createnuclear:lit"
LIGHT = 9
PARTICLE = "createnuclear:uranium_ore_dust"
COLOR = (57, 191, 82)
PARTICLE_OFFSET = 0.5625
ANIMATE_TRIGGER_RATE = 0.5
FACES = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
STEP_DEPTH = 0.2


def blockUnder(foot):
    return int(math.floor(foot[0])), int(math.floor(foot[1] - STEP_DEPTH)), int(math.floor(foot[2]))


def particlePos(blockPos, face, randoms):
    return tuple(blockPos[axis] + (0.5 + PARTICLE_OFFSET * face[axis] if face[axis] else randoms[axis])
                 for axis in range(3))
