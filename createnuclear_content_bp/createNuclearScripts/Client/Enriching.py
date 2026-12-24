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
FIRE_AMBIENT = "fire.fire"


def register(_ctx):
    listenClientEvent("BlockAnimateRandomTickEvent", _onAnimateTick)


def _smokePos(x, y, z):
    return (x + 0.5 + random.random() / 3.0 * random.choice((1, -1)), y + random.random() + random.random(),
            z + 0.5 + random.random() / 3.0 * random.choice((1, -1)))


def _onAnimateTick(args):
    name = args.get("blockName")
    if name == Enriching.FIRE:
        _burn(*(int(v) for v in args["blockPos"]))
    elif name == Enriching.CAMPFIRE and args.get("auxData") in Enriching.CAMPFIRE_LIT_AUX:
        _smoulder(*(int(v) for v in args["blockPos"]))


def _play(sound, x, y, z, volume, pitch):
    compFactory.CreateCustomAudio(levelId).PlayCustomMusic(sound, (x + 0.5, y + 0.5, z + 0.5), volume, pitch, False, None)


def _burn(x, y, z):
    if random.random() < 1.0 / 24:
        _play(FIRE_AMBIENT, x, y, z, 1.0 + random.random(), random.random() * 0.7 + 0.3)
    for _ in range(3):
        _particles.Create(Enriching.FIRE_SMOKE, (x + random.random(), y + random.random() * 0.5 + 0.5, z + random.random()),
                          (0, 0, 0))


def _smoulder(x, y, z):
    for _ in range(random.randint(2, 3)):
        _particles.Create(SMOKE, _smokePos(x, y, z), (0, 0, 0))
    if random.random() < 0.2:
        _particles.Create(LAVA, (x + 0.5, y + 0.5, z + 0.5), (0, 0, 0))
    if random.random() < 0.1:
        _play(CRACKLE, x, y, z, 0.5 + random.random(), random.random() * 0.7 + 0.6)
