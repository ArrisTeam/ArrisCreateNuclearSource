# -*- coding: utf-8 -*-

import random

from ..QuModLibs.Client import clientApi, levelId
from ..Shared import Enriching
from .EventListen import listenClientEvent

compFactory = clientApi.GetEngineCompFactory()
_particles = compFactory.CreateParticleSystem(None)
SMOKE = "minecraft:campfire_smoke_particle"
LAVA = "minecraft:lava_particle"
CRACKLE = "block.campfire.crackle"


def register(_ctx):
    listenClientEvent("BlockAnimateRandomTickEvent", _onAnimateTick)


def _smokePos(x, y, z):
    return (x + 0.5 + random.random() / 3.0 * random.choice((1, -1)), y + random.random() + random.random(),
            z + 0.5 + random.random() / 3.0 * random.choice((1, -1)))


def _onAnimateTick(args):
    if args.get("blockName") != Enriching.CAMPFIRE or args.get("auxData") not in Enriching.CAMPFIRE_LIT_AUX:
        return
    x, y, z = (int(v) for v in args["blockPos"])
    for _ in range(random.randint(2, 3)):
        _particles.Create(SMOKE, _smokePos(x, y, z), (0, 0, 0))
    if random.random() < 0.2:
        _particles.Create(LAVA, (x + 0.5, y + 0.5, z + 0.5), (0, 0, 0))
    if random.random() < 0.1:
        compFactory.CreateCustomAudio(levelId).PlayCustomMusic(CRACKLE, (x + 0.5, y + 0.5, z + 0.5),
                                                               0.5 + random.random(), random.random() * 0.7 + 0.6,
                                                               False, None)
