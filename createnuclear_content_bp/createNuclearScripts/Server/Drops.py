# -*- coding: utf-8 -*-

import random

from ..QuModLibs.Server import System as GameSystem, serverApi
from ..Shared import DropSpread

compFactory = serverApi.GetEngineCompFactory()


def dropItemStack(item, dimensionId, pos):
    for count, at, motion in DropSpread.containerDrops(int(item.get("count", 1) or 1), pos, random.random, random.randint):
        _spawn(dict(item, count=count), dimensionId, at, motion)


def popResource(item, dimensionId, pos):
    at, motion = DropSpread.resourceDrop(pos, random.random)
    _spawn(item, dimensionId, at, motion)


def _spawn(item, dimensionId, at, motion):
    entityId = GameSystem.CreateEngineItemEntity(item, dimensionId, at)
    if entityId:
        compFactory.CreateActorMotion(entityId).SetMotion(motion)
