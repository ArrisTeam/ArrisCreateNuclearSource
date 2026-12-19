# -*- coding: utf-8 -*-

import random

from ..CreateSDK.PlacementHelpers import isReplaceableName
from ..CreateSDK.WorldFx import playWorldSound
from ..QuModLibs.Server import System as GameSystem, levelId, serverApi
from ..Shared import Dispensers, Fluids
from . import DispenseBehaviors

compFactory = serverApi.GetEngineCompFactory()
DISPENSER_SLOTS = 9
_random = random.Random()
FLOWING = dict((fluid, flowing) for fluid, flowing, _bucket, _texture in Fluids.FLUIDS)
LIQUIDS = frozenset(name for fluid, flowing, _bucket, _texture in Fluids.FLUIDS for name in (fluid, flowing)) | frozenset((
    "minecraft:water", "minecraft:flowing_water", "minecraft:lava", "minecraft:flowing_lava"))


def register(_ctx):
    DispenseBehaviors.register(Fluids.BUCKET_SOURCES, _pour, Fluids.EMPTY_BUCKET, _afterEnginePour)


def _afterEnginePour(pos, dimensionId, _slot, bucket, facing):
    front = Dispensers.front(pos, facing)
    fluid = Fluids.BUCKET_SOURCES[bucket]
    blockInfo = compFactory.CreateBlockInfo(levelId)
    if (blockInfo.GetBlockNew(front, dimensionId) or {}).get("name") not in (fluid, FLOWING[fluid]):
        return
    if Fluids.vaporizes(fluid, dimensionId):
        blockInfo.SetBlockNew(front, {"name": "minecraft:air", "aux": 0}, 0, dimensionId)
        vaporize(front, dimensionId)
        return
    playWorldSound(Fluids.BUCKET_EMPTY_SOUNDS[bucket], (front[0] + 0.5, front[1] + 0.5, front[2] + 0.5), dimensionId, 1.0, 1.0)


def _pour(pos, dimensionId, slot, bucket, facing, dropped):
    front = Dispensers.front(pos, facing)
    blockInfo = compFactory.CreateBlockInfo(levelId)
    block = blockInfo.GetBlockNew(front, dimensionId) or {}
    target = block.get("name", "minecraft:air")
    if target != "minecraft:air" and not _replaceable(blockInfo, target):
        return
    GameSystem.DestroyEntity(dropped)
    if Fluids.vaporizes(Fluids.BUCKET_SOURCES[bucket], dimensionId):
        vaporize(front, dimensionId)
        _returnBucket(pos, dimensionId, slot, front)
        return
    if target != "minecraft:air" and target not in LIQUIDS:
        blockInfo.SpawnResources(target, front, int(block.get("aux", 0)), 1.0, 0, dimensionId)
    blockInfo.SetBlockNew(front, {"name": Fluids.BUCKET_SOURCES[bucket], "aux": 0}, 0, dimensionId)
    sound = Fluids.BUCKET_EMPTY_SOUNDS.get(bucket)
    if sound:
        playWorldSound(sound, (front[0] + 0.5, front[1] + 0.5, front[2] + 0.5), dimensionId, 1.0, 1.0)
    _returnBucket(pos, dimensionId, slot, front)


def vaporize(pos, dimensionId):
    center = (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5)
    playWorldSound(Fluids.VAPORIZE_SOUND, center, dimensionId, 0.5, Fluids.vaporizePitch(_random.random(), _random.random()))


def _replaceable(blockInfo, name):
    if isReplaceableName(name) or name in LIQUIDS:
        return True
    return (blockInfo.GetBlockBasicInfo(name) or {}).get("solid") is False


def _returnBucket(pos, dimensionId, slot, front):
    itemComp = compFactory.CreateItem(levelId)
    empty = {"newItemName": Fluids.EMPTY_BUCKET, "newAuxValue": 0, "count": 1}
    for candidate in [slot] + [index for index in range(DISPENSER_SLOTS) if index != slot]:
        if not itemComp.GetContainerItem(pos, candidate, dimensionId):
            if itemComp.SpawnItemToContainer(empty, candidate, pos, dimensionId):
                return
    GameSystem.CreateEngineItemEntity(empty, dimensionId, tuple(c + 0.5 for c in front))
