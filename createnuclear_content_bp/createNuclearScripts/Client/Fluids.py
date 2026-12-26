# -*- coding: utf-8 -*-

import math

from ..CreateSDK.Log import diagnostic
from ..QuModLibs.Client import clientApi, levelId
from ..Shared.Fluids import (BUCKET_AMOUNT, EMPTY_BUCKET, FLUID_FOG, FLUIDS, FOG_START, LIQUID_BLOCKS, fogColor, langKey,
                             liquidHeight)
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


def _fluidAt(camera):
    cell = tuple(int(math.floor(value)) for value in camera)
    blockInfo = LocalComps.levelComp("BlockInfo")
    block = blockInfo.GetBlock(cell)
    fluid = LIQUID_BLOCKS.get(block[0]) if block else None
    if fluid is not None:
        above = blockInfo.GetBlock((cell[0], cell[1] + 1, cell[2]))
        covered = bool(above) and LIQUID_BLOCKS.get(above[0]) == fluid
        if camera[1] - cell[1] < liquidHeight(block[1], covered):
            return fluid
    system = clientApi.GetSystem("ValkyrienBE", "ValkyrienBEClientSystem")
    read = getattr(system, "GetBodyNuclearFluidAt", None)
    return read(camera) if read else None


def _onFogTick(_args=None):
    camera = LocalComps.levelComp("Camera").GetPosition()
    fluid = _fluidAt(camera) if camera else None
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
