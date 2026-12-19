# -*- coding: utf-8 -*-

import random

from ..QuModLibs.Server import DestroyEntity, System as GameSystem, levelId, serverApi
from ..Shared import DropSpread

compFactory = serverApi.GetEngineCompFactory()


def normalizeAux(args, names):
    itemComp = compFactory.CreateItem(levelId)
    for entityId in args.get("dropEntityIds") or ():
        item = itemComp.GetDroppedItem(entityId)
        if not item or item.get("newItemName") not in names or not item.get("newAuxValue"):
            continue
        pos = compFactory.CreatePos(entityId).GetPos()
        DestroyEntity(entityId)
        GameSystem.CreateEngineItemEntity({"newItemName": item["newItemName"], "newAuxValue": 0,
                                           "count": item.get("count", 1)}, args.get("dimensionId", 0), pos)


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
