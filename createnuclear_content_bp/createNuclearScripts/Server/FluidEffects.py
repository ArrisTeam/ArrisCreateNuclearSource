# -*- coding: utf-8 -*-

import random

from ..CreateSDK.LavaReactions import registerLavaInteraction
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.WorldFx import playWorldSound
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import FluidEffects, Radiation
from . import Advancements
from .Enriching import dowseArea
from .EventListen import listenServerEvent
from .Living import isLiving, takesPotions
from .Radiation import canBeIrradiated, contaminate

compFactory = serverApi.GetEngineCompFactory()
_enum = serverApi.GetMinecraftEnum()
_HEALTH = _enum.AttrType.HEALTH
_PRUNE_PERIOD = 600


class _State(object):
    def __init__(self):
        self.ticks = 0
        self.freeze = FluidEffects.FreezeTracker()
        self.thorium = FluidEffects.ExitTracker()
        self.once = FluidEffects.OncePerTick()
        self.uranium = FluidEffects.Periodic(FluidEffects.URANIUM_CONTAGION_PERIOD)
        self.air = FluidEffects.Periodic(FluidEffects.AIR_PERIOD)


_state = _State()


def register(_ctx):
    listenServerEvent("OnEntityInsideBlockServerEvent", _onEntityInside)
    listenServerEvent("OnSimTickServerEvent", _onTick)
    for fluid, (sourceResult, flowingResult) in sorted(FluidEffects.LAVA_INTERACTIONS.items()):
        if not registerLavaInteraction(fluid, sourceResult, flowingResult):
            diagnostic("lava interaction %s: remove listeners not opened" % fluid)


def registerOpenPipe(ctx):
    for fluid, handler in ((Radiation.PIPE_LEAK_FLUID, _onUraniumPour), (FluidEffects.WATER_POUR_FLUID, _onNitrogenPour)):
        result = ctx.ext.fluids.registerOpenPipeEffect(fluid, handler, worldLiquid=True)
        if not (result or {}).get("ok"):
            diagnostic("open pipe effect %s not registered: %s" % (fluid, (result or {}).get("error")))


def _onUraniumPour(ctx):
    if _state.ticks % Radiation.PIPE_LEAK_PERIOD:
        return
    low, high = ctx["area"]
    for entityId in compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, high, ctx["dimensionId"]) or ():
        if canBeIrradiated(entityId) and takesPotions(entityId):
            contaminate(entityId, Radiation.PIPE_LEAK_DOSE, Radiation.PIPE_LEAK_TICKS)


def _onNitrogenPour(ctx):
    if _state.ticks % FluidEffects.WATER_POUR_PERIOD:
        return
    low, high = ctx["area"]
    for entityId in compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, high, ctx["dimensionId"]) or ():
        _putOut(compFactory.CreateAttr(entityId))
    dowseArea(low, high, ctx["dimensionId"])


def _putOut(attr):
    if attr.IsEntityOnFire():
        attr.SetEntityOnFire(0, 0)


def _onTick(*_args):
    _state.ticks += 1
    if _state.ticks % _PRUNE_PERIOD == 0:
        _state.freeze.prune(_state.ticks)
        _state.uranium.prune(_state.ticks)
        _state.air.prune(_state.ticks)
    if _state.thorium.last:
        for entityId in _state.thorium.exited(_state.ticks):
            compFactory.CreateAttr(entityId).SetEntityOnFire(FluidEffects.LAVA_BURN_SECONDS)


def _onEntityInside(args):
    touchFluid(args.get("blockName"), args.get("entityId"), mounted=False)


def touchFluid(blockName, entityId, mounted=True):
    """Shared contact for the terrain event and a mounted fluid cell."""
    kind = FluidEffects.KIND_OF_BLOCK.get(blockName)
    if kind is None:
        return
    if not entityId or not _state.once.first((entityId, kind), _state.ticks) or not isLiving(entityId):
        return
    entityName = compFactory.CreateEngineType(entityId).GetEngineTypeStr()
    player = entityName == "minecraft:player"
    if player and compFactory.CreateGame(levelId).GetPlayerGameType(entityId) == _enum.GameType.Spectator:
        return
    if _state.air.due(entityId, _state.ticks):
        breath = compFactory.CreateBreath(entityId)
        full = breath.GetMaxAirSupply()
        if full:
            breath.SetCurrentAirSupply(full)
    if kind == FluidEffects.URANIUM:
        if _state.uranium.due(entityId, _state.ticks):
            contaminate(entityId, Radiation.URANIUM_FLUID_DOSE, Radiation.URANIUM_FLUID_TICKS)
        return
    attr = compFactory.CreateAttr(entityId)
    if kind == FluidEffects.THORIUM:
        _lavaHurt(entityId, attr)
        return
    _putOut(attr)
    if mounted:
        # The engine applies netease:liquid.mob_effects only to world blocks.
        name, duration, amplifier = FluidEffects.NITROGEN_SLOWNESS
        compFactory.CreateEffect(entityId).AddEffectToEntity(name, duration, amplifier, False)
    if player and compFactory.CreatePlayer(entityId).isSwimming():
        Advancements.award(entityId, "cryogenic_baptism")
    if _state.freeze.inside(entityId, _state.ticks):
        compFactory.CreateHurt(entityId).Hurt(FluidEffects.freezeDamage(entityName), "freezing", None, None, False)


def _lavaHurt(entityId, attr):
    _state.thorium.inside(entityId, _state.ticks)
    attr.SetEntityOnFire(FluidEffects.LAVA_BURN_SECONDS)
    health = attr.GetAttrValue(_HEALTH)
    compFactory.CreateHurt(entityId).Hurt(FluidEffects.LAVA_DAMAGE, "lava", None, None, False)
    if (attr.GetAttrValue(_HEALTH) or 0) < (health or 0):
        playWorldSound("random.fizz", compFactory.CreatePos(entityId).GetFootPos(),
                       compFactory.CreateDimension(entityId).GetEntityDimensionId(), 0.4, 2.0 + random.random() * 0.4)
