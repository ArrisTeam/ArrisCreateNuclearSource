# -*- coding: utf-8 -*-

import random

from ..QuModLibs.Client import clientApi, levelId
from ..Shared import UraniumOre
from .EventListen import listenClientEvent

compFactory = clientApi.GetEngineCompFactory()
_particles = compFactory.CreateParticleSystem(None)
_ORES = frozenset(UraniumOre.ORES)


def register(_ctx):
    listenClientEvent("BlockAnimateRandomTickEvent", _onAnimateTick)


def _onAnimateTick(args):
    if args.get("blockName") not in _ORES or not args.get("auxData"):
        return
    blockPos = tuple(int(v) for v in args["blockPos"])
    blockInfo = compFactory.CreateBlockInfo(levelId)
    for face in UraniumOre.FACES:
        neighbor = (blockPos[0] + face[0], blockPos[1] + face[1], blockPos[2] + face[2])
        if (blockInfo.GetBlock(neighbor) or ("",))[0] != "minecraft:air":
            continue
        pos = UraniumOre.particlePos(blockPos, face, (random.random(), random.random(), random.random()))
        _particles.Create(UraniumOre.PARTICLE, pos, (0, 0, 0))
