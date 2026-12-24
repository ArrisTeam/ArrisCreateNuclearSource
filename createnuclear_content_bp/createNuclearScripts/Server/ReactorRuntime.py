# -*- coding: utf-8 -*-

import math

from ..CreateSDK.Ecs import System, registerSystem
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Reactor, ReactorBlueprint, ReactorDisplay, ReactorHeat, ReactorInputs, Settings
from ..Shared.ReactorComponents import CONTROLLER_COMPONENT, FLUID_INPUT_COMPONENT, decodePositions
from . import Reactor as ServerReactor
from . import IrradiatedLand, NuclearExplosion, ReactorAlarms, ReactorFrames, ReactorNotify, ReactorOutputs, WorldSettings
from .ReactorInputs import extractFluid, fluidInputAt, rodSlot, takeRods

compFactory = serverApi.GetEngineCompFactory()
NOTICE_KEY = "createnuclear.notification.reactor."
SECONDS_KEY = "createnuclear.generic.unit.seconds"
CYCLE_SAVE_PERIOD = 20
ROD_READ_PERIOD = 4
IDLE_ROD_READ_PERIOD = 20
DISPLAY_PERIOD = 4
_states = {}
_tick = [0]


class _RunState(object):
    def __init__(self, comp):
        self.overheat = ReactorHeat.OverheatController()
        self.meltdown = ReactorHeat.MeltdownMonitor()
        self.cycle = ReactorHeat.ConsumptionCycle.decode(comp.cycle)
        self.fluidBuffer = 0.0
        self.lastRunHeat = int(comp.heat or 0)
        self.lastAppliedHeat = 0
        self.exploding = False
        self.rods = None
        self.shown = None

    def displayDue(self, gameTick, fluid):
        if self.shown is not None and self.shown[1] == fluid and gameTick - self.shown[0] < DISPLAY_PERIOD:
            return False
        self.shown = (gameTick, fluid)
        return True


def stateOf(entity):
    return _states.get(entity.id)


def _componentAt(entity, name):
    return entity.getComponent(name) if entity is not None else None


def _rodCounts(comp, dimensionId, state, gameTick):
    cached = state.rods if state is not None else None
    key, period = (comp.rodInputs, bool(comp.pattern)), ROD_READ_PERIOD if comp.pattern else IDLE_ROD_READ_PERIOD
    if cached is not None and cached[0] == key and gameTick - cached[1] < period:
        return dict(cached[2])
    available = {}
    for pos in decodePositions(comp.rodInputs):
        rod, count = rodSlot(pos, dimensionId)
        if ReactorInputs.isRod(rod):
            available[rod] = available.get(rod, 0) + count
    if state is not None:
        state.rods = (key, gameTick, dict(available))
    return available


def readInputs(comp, dimensionId, state=None, gameTick=0):
    available = _rodCounts(comp, dimensionId, state, gameTick)
    fluidPositions = decodePositions(comp.fluidInputs)
    tanks = [tank for tank in (_componentAt(fluidInputAt(dimensionId, pos), FLUID_INPUT_COMPONENT)
                               for pos in fluidPositions) if tank is not None]
    fluid = ReactorHeat.coolantOf([tank.fluid for tank in tanks if tank.fluid and tank.amount > 0])
    amount = sum(int(tank.amount) for tank in tanks if tank.fluid == fluid) if fluid else 0
    return available, fluid, amount, tanks, len(fluidPositions)


def _inputsAway(comp, dimensionId):
    for pos in decodePositions(comp.fluidInputs):
        if fluidInputAt(dimensionId, pos) is None and (
                (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dimensionId) or {}).get("name") == Reactor.FLUID_INPUT
                or not ServerReactor.chunkLoaded(pos, dimensionId)):
            return True
    return False


def _writeDisplay(comp, available, tanks):
    fluids = {}
    for tank in tanks:
        if tank.fluid and tank.amount > 0:
            fluids[tank.fluid] = fluids.get(tank.fluid, 0) + int(tank.amount)
    display = ReactorDisplay.encode(available, fluids, sum(int(tank.capacity) for tank in tanks))
    if comp.display != display:
        comp.display = display


def _drainFluid(state, fluid, amount, size, tanks):
    if fluid is None or amount <= 1:
        return
    state.fluidBuffer += ReactorHeat.fluidPerTick(ReactorHeat.fluidType(fluid), size)
    if state.fluidBuffer < 1.0:
        return
    need = int(math.floor(state.fluidBuffer))
    remaining = need
    for tank in tanks:
        if remaining <= 0:
            break
        if tank.fluid and tank.amount > 0:
            remaining -= extractFluid(tank, tank.fluid, min(remaining, int(tank.amount)), quiet=True)
    if remaining < need:
        state.fluidBuffer -= need


def _consumeRod(comp, dimensionId, item):
    for pos in decodePositions(comp.rodInputs):
        if rodSlot(pos, dimensionId)[0] == item:
            takeRods(pos, dimensionId, 1)
            return


def _setActive(comp, pos, dimensionId, active):
    if bool(comp.active) != active:
        comp.active = active
        ServerReactor.setControllerStates(pos, dimensionId, active=active)


def _sendNotice(pos, notice):
    key, color, seconds = notice
    parts = [NOTICE_KEY + key]
    if seconds is not None:
        parts += [("text", str(seconds)), SECONDS_KEY]
    ReactorNotify.actionbar(pos, color, parts)


def _explode(comp, pos, dimensionId):
    ReactorNotify.title(pos, "dark_red", [NOTICE_KEY + "destroyed"], [NOTICE_KEY + "meltdown_finished"], (10, 60, 20))
    fuel = ReactorBlueprint.counts(comp.pattern)[0] if comp.pattern else 0
    size = ReactorHeat.explosionSize(comp.size, fuel)
    pattern, comp.pattern = comp.pattern, ""
    if pattern:
        from .Drops import dropItemStack

        dropItemStack(ReactorBlueprint.blueprintItem(pattern, comp.blueprintData), dimensionId, pos)
    NuclearExplosion.detonate(pos, dimensionId, size)
    compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": "minecraft:air", "aux": 0}, 0, dimensionId)
    if WorldSettings.enabled(Settings.NUKE_IRRADIATES_LAND):
        IrradiatedLand.irradiate(pos, dimensionId, size)


def _run(comp, pos, dimensionId, state, gameTick):
    pattern = comp.pattern
    available, fluid, amount, tanks, fluidInputCount = readInputs(comp, dimensionId, state, gameTick)
    if state.displayDue(gameTick, fluid):
        _writeDisplay(comp, available, tanks)
        ReactorFrames.update(comp, pos, dimensionId, tanks)
    fType = ReactorHeat.fluidType(fluid)
    balance = ReactorHeat.heatBalance(pattern, available) if pattern else (0, 0)
    running = ReactorHeat.canRun(pattern, available, fluidInputCount, comp.assembled)
    _setActive(comp, pos, dimensionId, bool(comp.assembled and running))
    if not running:
        ReactorOutputs.apply(comp.outputs, dimensionId, 0)
        if not (pattern and comp.assembled and ReactorHeat.allAvailable(pattern, available)):
            return 0
        state.overheat.update(balance, state.lastRunHeat, amount, fType)
        return ReactorHeat.computeHeat(pattern, available, state.overheat.overHeat)
    state.overheat.update(balance, state.lastRunHeat, amount, fType)
    heat = state.lastRunHeat = ReactorHeat.computeHeat(pattern, available, state.overheat.overHeat)
    _drainFluid(state, fluid, amount, comp.size, tanks)
    consumed = state.cycle.update(pattern, gameTick % ReactorHeat.CHECK_PATTERN_PERIOD == 0)
    for item in consumed:
        _consumeRod(comp, dimensionId, item)
    if consumed:
        state.rods = None
    if consumed or gameTick % CYCLE_SAVE_PERIOD == 0:
        text = state.cycle.encode()
        if text != comp.cycle:
            comp.cycle = text
    if not ReactorHeat.isDanger(heat, comp.size) and comp.outputs:
        if abs(heat - state.lastAppliedHeat) >= ReactorHeat.RPM_DIVIDER // 2:
            state.lastAppliedHeat = heat
        ReactorOutputs.apply(comp.outputs, dimensionId, state.lastAppliedHeat)
    return heat


def tickController(entity, gameTick):
    comp = entity.getComponent(CONTROLLER_COMPONENT)
    if comp is None:
        return
    state = _states.get(entity.id)
    if state is None:
        if not (comp.assembled or comp.heat or comp.active or comp.alarms or comp.fluidInputs or comp.outputs):
            return
        state = _states[entity.id] = _RunState(comp)
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    if state.exploding or (comp.assembled and not comp.registeredAt) or _inputsAway(comp, dimensionId):
        return
    heat = int(comp.heat or 0) if comp.pattern else 0
    danger = ReactorHeat.isDanger(heat, comp.size)
    ReactorAlarms.update(comp.alarms, dimensionId, danger, comp)
    status, notice = state.meltdown.tick(danger, gameTick)
    if notice is not None:
        _sendNotice(pos, notice)
    if status == ReactorHeat.MeltdownMonitor.EXPLODE:
        state.exploding = True
        _explode(comp, pos, dimensionId)
        return
    heat = _run(comp, pos, dimensionId, state, gameTick)
    if int(comp.heat or 0) != heat:
        comp.heat = heat


def register(_ctx):
    @registerSystem("ServerWorld", priority=410)
    class CreateNuclearReactorRuntimeSystem(System):

        requiredComponents = [CONTROLLER_COMPONENT]

        def update(self, dt=0):
            _tick[0] += 1
            for entity in list(self._matchedEntities):
                if entity.active:
                    tickController(entity, _tick[0])

        def onEntityRemoved(self, entity):
            _states.pop(entity.id, None)
            super(CreateNuclearReactorRuntimeSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            _states.pop(entity.id, None)
            super(CreateNuclearReactorRuntimeSystem, self).onEntitySilentRemoved(entity)
