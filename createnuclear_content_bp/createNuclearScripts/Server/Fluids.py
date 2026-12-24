# -*- coding: utf-8 -*-

import time

from ..CreateSDK.CraftingRemainders import CRAFTING_REMAINDERS
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.Wrench import mayBuild
from ..QuModLibs.Server import Call, serverApi
from ..Shared import Dispensers
from ..Shared import Fluids
from ..Shared.Fluids import (BUCKET_AMOUNT, BUCKET_SOUNDS, BUCKET_SOURCES, BUCKET_TAKING_BLOCKS, EMPTY_BUCKET, FLUIDS,
                             VAPORIZING_FLUIDS, vaporizes)
from . import UseCooldown
from .EventListen import listenServerEvent
from .FluidDispense import vaporize

compFactory = serverApi.GetEngineCompFactory()
_enum = serverApi.GetMinecraftEnum()
_lastSwap = {}
SWAP_REPEAT_SECONDS = 0.25


def _report(what, fluid, result):
    if not (result or {}).get("ok"):
        diagnostic("fluid %s %s not registered: %s" % (fluid, what, (result or {}).get("error")))


def register(ctx):
    fluids = ctx.ext.fluids
    for fluid, flowing, bucket, texture in FLUIDS:
        _report("appearance", fluid, fluids.register(fluid, texture=texture, alpha=1.0, translucent=False))
        _report("emptying", fluid, fluids.registerEmptying(bucket, fluid, BUCKET_AMOUNT, EMPTY_BUCKET))
        _report("filling", fluid, fluids.registerFilling(EMPTY_BUCKET, fluid, BUCKET_AMOUNT, bucket))
        if ctx.hasCapability("world_liquids"):
            if ctx.hasCapability("world_liquid_evaporation"):
                result = fluids.registerWorldLiquid(fluid, fluid, flowing, bottomless=False,
                                                    evaporates=fluid in VAPORIZING_FLUIDS)
            else:
                result = fluids.registerWorldLiquid(fluid, fluid, flowing, bottomless=False)
            _report("world liquid", fluid, result)
        if ctx.hasCapability("fluid_bucket_sounds"):
            _report("bucket sounds", fluid, fluids.registerBucketSounds(fluid, *BUCKET_SOUNDS[fluid]))
    listenServerEvent("ServerItemUseOnEvent", _onBucketUse)
    listenServerEvent("DelServerPlayerEvent", _onPlayerLeft)
    for _fluid, _flowing, bucket, _texture in FLUIDS:
        CRAFTING_REMAINDERS[bucket] = EMPTY_BUCKET


def _onPlayerLeft(args):
    playerId = args.get("id")
    _lastSwap.pop(playerId, None)
    UseCooldown.forget(playerId)


def _onBucketUse(args):
    if not args.get("ret") and args.get("blockName") not in BUCKET_TAKING_BLOCKS:
        useBucket(args)


def useBucket(args):
    item = (args.get("itemDict") or {}).get("newItemName")
    fluid = BUCKET_SOURCES.get(item)
    dimensionId = args.get("dimensionId", 0)
    if fluid is None or not vaporizes(fluid, dimensionId):
        swap = Fluids.bucketSoundSwap(item, args.get("blockName"))
        if swap is not None:
            _announceSwap(args["entityId"], dimensionId, swap)
        return
    playerId = args["entityId"]
    if not mayBuild(serverApi, playerId):
        return
    args["ret"] = True
    if not UseCooldown.cooledDown(playerId):
        return
    offset = Dispensers.FACING.get(args.get("face"), (0, 1, 0))
    cell = (args["x"] + offset[0], args["y"] + offset[1], args["z"] + offset[2])
    vaporize(cell, dimensionId)
    Call(playerId, Fluids.VAPORIZE_RPC, cell)
    if compFactory.CreateGame(serverApi.GetLevelId()).GetPlayerGameType(playerId) != _enum.GameType.Creative:
        itemComp = compFactory.CreateItem(playerId)
        itemComp.SetPlayerAllItems({(_enum.ItemPosType.INVENTORY, itemComp.GetSelectSlotId()):
                                    {"newItemName": EMPTY_BUCKET, "newAuxValue": 0, "count": 1}})


def _announceSwap(playerId, dimensionId, swap):
    now = time.time()
    last = _lastSwap.get(playerId)
    if last is not None and last[1] == swap and now - last[0] < SWAP_REPEAT_SECONDS:
        return
    _lastSwap[playerId] = (now, swap)
    pos = compFactory.CreatePos(playerId).GetFootPos()
    if not pos:
        return
    reach = Fluids.SOUND_SWAP_LISTENERS * Fluids.SOUND_SWAP_LISTENERS
    for listener in serverApi.GetPlayerList() or ():
        if compFactory.CreateDimension(listener).GetEntityDimensionId() != dimensionId:
            continue
        there = compFactory.CreatePos(listener).GetFootPos()
        if there and sum((a - b) * (a - b) for a, b in zip(there, pos)) <= reach:
            Call(listener, Fluids.SOUND_SWAP_RPC, tuple(pos), swap[0], swap[1])
