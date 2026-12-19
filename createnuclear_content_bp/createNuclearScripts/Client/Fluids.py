# -*- coding: utf-8 -*-

import math
import time

from ..CreateSDK.Log import diagnostic
from ..QuModLibs.Client import clientApi, levelId
from ..Shared import Dispensers
from ..Shared.Fluids import (BUCKET_AMOUNT, BUCKET_SOURCES, BUCKET_TAKING_BLOCKS, EMPTY_BUCKET, FLUID_FOG, FLUIDS, FOG_START,
                             LIQUID_BLOCKS, VAPORIZE_PARTICLE, fogColor, langKey, vaporizes)
from . import LocalComps
from .EventListen import listenClientEvent

_fogFluid = [None]


def _report(what, fluid, result):
    if not (result or {}).get("ok"):
        diagnostic("fluid %s %s not registered: %s" % (fluid, what, (result or {}).get("error")))


def _utf8(text):
    return text if isinstance(text, str) else text.encode("utf-8")


def register(ctx):
    fluids = ctx.ext.fluids
    game = clientApi.GetEngineCompFactory().CreateGame(levelId)
    for fluid, _flowing, bucket, texture in FLUIDS:
        _report("appearance", fluid, fluids.register(fluid, texture=texture, alpha=1.0, translucent=False))
        _report("emptying", fluid, fluids.registerEmptying(bucket, fluid, BUCKET_AMOUNT, EMPTY_BUCKET))
        _report("filling", fluid, fluids.registerFilling(EMPTY_BUCKET, fluid, BUCKET_AMOUNT, bucket))
        if ctx.hasCapability("fluid_display_names"):
            _report("name", fluid, fluids.registerDisplayName(fluid, _utf8(game.GetChinese(langKey(fluid)))))
    listenClientEvent("OnScriptTickClient", _onFogTick)
    listenClientEvent("ClientItemUseOnEvent", _onLocalVaporize)


def _onFogTick(_args=None):
    camera = LocalComps.levelComp("Camera").GetPosition()
    fluid = None
    if camera:
        cell = tuple(int(math.floor(value)) for value in camera)
        block = LocalComps.levelComp("BlockInfo").GetBlock(cell)
        fluid = LIQUID_BLOCKS.get(block[0]) if block else None
    if fluid == _fogFluid[0]:
        return
    _fogFluid[0] = fluid
    fog = LocalComps.levelComp("Fog")
    if fluid is None:
        fog.ResetFogColor()
        fog.ResetFogLength()
        return
    color, end = FLUID_FOG[fluid]
    fog.SetFogColor(fogColor(color))
    fog.SetFogLength(FOG_START, end)


VAPORIZE_REPEAT_SECONDS = 0.25
_lastVaporize = [0.0]


def _onLocalVaporize(args):
    if args.get("entityId") != clientApi.GetLocalPlayerId() or args.get("blockName") in BUCKET_TAKING_BLOCKS:
        return
    fluid = BUCKET_SOURCES.get((args.get("itemDict") or {}).get("newItemName"))
    if fluid is None or not vaporizes(fluid, clientApi.GetEngineCompFactory().CreateGame(levelId).GetCurrentDimension()):
        return
    now = time.time()
    if now - _lastVaporize[0] < VAPORIZE_REPEAT_SECONDS:
        return
    _lastVaporize[0] = now
    offset = Dispensers.FACING.get(args.get("face"), (0, 1, 0))
    center = (args["x"] + offset[0] + 0.5, args["y"] + offset[1] + 0.5, args["z"] + offset[2] + 0.5)
    clientApi.GetEngineCompFactory().CreateParticleSystem(None).Create(VAPORIZE_PARTICLE, center, (0, 0, 0))
