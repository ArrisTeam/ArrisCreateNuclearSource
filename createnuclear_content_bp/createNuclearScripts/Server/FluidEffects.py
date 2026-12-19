# -*- coding: utf-8 -*-

from ..CreateSDK.LavaReactions import registerLavaInteraction
from ..CreateSDK.Log import diagnostic
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import FluidEffects, Radiation
from . import Advancements
from .Radiation import contaminate
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_MOB = serverApi.GetMinecraftEnum().EntityType.Mob
_PRUNE_PERIOD = 600


class _State(object):
    def __init__(self):
        self.ticks = 0
        self.freeze = FluidEffects.FreezeTracker()
        self.thorium = FluidEffects.ExitTracker()
        self.once = FluidEffects.OncePerTick()
        self.uranium = FluidEffects.Periodic(FluidEffects.URANIUM_CONTAGION_PERIOD)


_state = _State()


def register(_ctx):
    listenServerEvent("OnEntityInsideBlockServerEvent", _onEntityInside)
    listenServerEvent("OnSimTickServerEvent", _onTick)
    for fluid, (sourceResult, flowingResult) in sorted(FluidEffects.LAVA_INTERACTIONS.items()):
        if not registerLavaInteraction(fluid, sourceResult, flowingResult):
            diagnostic("lava interaction %s: remove listeners not opened" % fluid)


def registerOpenPipe(ctx):
    result = ctx.ext.fluids.registerOpenPipeEffect(Radiation.PIPE_LEAK_FLUID, _onUraniumPour, worldLiquid=True)
    if not (result or {}).get("ok"):
        diagnostic("open pipe effect %s not registered: %s" % (Radiation.PIPE_LEAK_FLUID, (result or {}).get("error")))


def _onUraniumPour(ctx):
    if _state.ticks % Radiation.PIPE_LEAK_PERIOD:
        return
    low, high = ctx["area"]
    for entityId in compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, high, ctx["dimensionId"]) or ():
        if (compFactory.CreateEngineType(entityId).GetEngineType() or 0) & _MOB:
            contaminate(entityId, Radiation.PIPE_LEAK_DOSE, Radiation.PIPE_LEAK_TICKS)


def _onTick(*_args):
    _state.ticks += 1
    if _state.ticks % _PRUNE_PERIOD == 0:
        _state.freeze.prune(_state.ticks)
        _state.uranium.prune(_state.ticks)
    if _state.thorium.last:
        for entityId in _state.thorium.exited(_state.ticks):
            compFactory.CreateAttr(entityId).SetEntityOnFire(FluidEffects.LAVA_BURN_SECONDS)


def _onEntityInside(args):
    kind = FluidEffects.KIND_OF_BLOCK.get(args.get("blockName"))
    if kind is None:
        return
    entityId = args.get("entityId")
    if not entityId or not _state.once.first((entityId, kind), _state.ticks):
        return
    if not (compFactory.CreateEngineType(entityId).GetEngineType() or 0) & _MOB:
        return
    if kind == FluidEffects.URANIUM:
        if _state.uranium.due(entityId, _state.ticks):
            contaminate(entityId, Radiation.URANIUM_FLUID_DOSE, Radiation.URANIUM_FLUID_TICKS)
        return
    attr = compFactory.CreateAttr(entityId)
    if kind == FluidEffects.THORIUM:
        _state.thorium.inside(entityId, _state.ticks)
        attr.SetEntityOnFire(FluidEffects.LAVA_BURN_SECONDS)
        compFactory.CreateHurt(entityId).Hurt(FluidEffects.LAVA_DAMAGE, "lava", None, None, False)
        return
    if attr.IsEntityOnFire():
        attr.SetEntityOnFire(0, 0)
    if compFactory.CreateEngineType(entityId).GetEngineTypeStr() == "minecraft:player" and (
            compFactory.CreatePlayer(entityId).isSwimming()):
        Advancements.award(entityId, "cryogenic_baptism")
    if _state.freeze.inside(entityId, _state.ticks):
        compFactory.CreateHurt(entityId).Hurt(FluidEffects.FREEZE_DAMAGE, "freezing", None, None, False)
