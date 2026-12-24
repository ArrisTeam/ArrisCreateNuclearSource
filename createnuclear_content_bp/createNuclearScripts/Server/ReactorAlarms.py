# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.ServerRedstone import follow, refresh
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Reactor
from ..Shared.ReactorComponents import ALARM_BEHAVIOURS, ALARM_COMPONENT, ALARM_COMPONENTS, decodePositions
from . import Advancements, ReactorAlarmSounds
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_alarms = {}


def _comp(dimensionId, pos):
    entity = _alarms.get((dimensionId, tuple(pos)))
    return entity.getComponent(ALARM_COMPONENT) if entity is not None else None


def setPowered(dimensionId, pos, powered, controller=None):
    comp = _comp(dimensionId, pos)
    if comp is not None and bool(comp.powered) != powered:
        comp.powered = powered
        ReactorAlarmSounds.changed()
        if powered and controller is not None:
            Advancements.awardOwner(controller, "silence_the_core")


def update(alarmsText, dimensionId, danger, controller=None):
    for pos in decodePositions(alarmsText):
        if _comp(dimensionId, pos) is None:
            ReactorAlarmSounds.order(dimensionId, pos, danger)
        else:
            setPowered(dimensionId, pos, danger, controller)


def _hasSignal(dimensionId, pos):
    return (compFactory.CreateRedStone(levelId).GetStrength(tuple(pos), dimensionId) or 0) > 0


def _readRedstone(dimensionId, pos):
    if _hasSignal(dimensionId, pos):
        setPowered(dimensionId, pos, True)


def _reread(dimensionId, pos):
    if refresh:
        refresh(pos, dimensionId)
    else:
        setPowered(dimensionId, pos, _hasSignal(dimensionId, pos))


def recheck(alarmsText, dimensionId):
    for pos in decodePositions(alarmsText):
        _reread(dimensionId, pos)


def _onNeighborChanged(args):
    if args.get("blockName") == Reactor.ALARM:
        _reread(args.get("dimensionId", 0), (args["posX"], args["posY"], args["posZ"]))


def _alarmPowered(pos, dimensionId):
    comp = _comp(dimensionId, pos)
    return None if comp is None else bool(comp.powered)


def _isRinging(dimensionId, pos):
    return bool(_alarmPowered(pos, dimensionId))


def _setAlarmPowered(pos, dimensionId, powered):
    setPowered(dimensionId, pos, powered)


def _onStrengthChanged(args):
    if args.get("blockName") != Reactor.ALARM:
        return
    setPowered(args.get("dimensionId", 0), (args["posX"], args["posY"], args["posZ"]), (args.get("newStrength") or 0) > 0)


def register(ctx):
    ctx.ext.registerBlock(Reactor.ALARM, components=ALARM_COMPONENTS, behaviours=ALARM_BEHAVIOURS)

    @registerSystem("ServerWorld", priority=404)
    class CreateNuclearReactorAlarmSystem(System):
        requiredComponents = [ALARM_COMPONENT]

        def onEntityAdded(self, entity):
            super(CreateNuclearReactorAlarmSystem, self).onEntityAdded(entity)
            key = (entity.dimensionId, tuple(entity.blockPos))
            _alarms[key] = entity
            compFactory.CreateGame(levelId).AddTimer(0.05, _readRedstone, key[0], key[1])

        def update(self, dt=0):
            ReactorAlarmSounds.tick(_alarms, _isRinging)

        def onEntityRemoved(self, entity):
            _forget(entity)
            ReactorAlarmSounds.gone((entity.dimensionId, tuple(entity.blockPos)))
            super(CreateNuclearReactorAlarmSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            _forget(entity)
            super(CreateNuclearReactorAlarmSystem, self).onEntitySilentRemoved(entity)

    ReactorAlarmSounds.register()
    if follow:
        follow((Reactor.ALARM,), _alarmPowered, _setAlarmPowered)
    else:
        listenServerEvent("BlockStrengthChangedServerEvent", _onStrengthChanged)
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)


def _forget(entity):
    key = (entity.dimensionId, tuple(entity.blockPos))
    if _alarms.get(key) is entity:
        del _alarms[key]
