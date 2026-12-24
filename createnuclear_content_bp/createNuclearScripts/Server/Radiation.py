# -*- coding: utf-8 -*-

import math

from ..CreateSDK.StatusEffects import StatusEffect, addEffect, getEffect, registerEffect, removeEffect
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Radiation, Settings
from . import IrradiatedLand, WorldSettings
from .EventListen import listenServerEvent
from .Living import isLiving

compFactory = serverApi.GetEngineCompFactory()
_enum = serverApi.GetMinecraftEnum()
_ENTITY_ATTACK = "entity_attack"
_PRUNE_PERIOD = 600


class _State(object):
    def __init__(self):
        self.ticks = 0
        self.contagion = Radiation.Contagion()
        self.equipped = set()
        self.sources = []
        self.spared = set()


_state = _State()
_resistances = {}
_UNAFFECTED = Radiation.ENTITY_BLACKLIST | frozenset(Radiation.IMMUNE_ENTITIES) | Radiation.EFFECT_PROOF


class RadiationEffect(StatusEffect):

    identifier = Radiation.RADIATION

    def tickPeriod(self, amplifier):
        return Radiation.EFFECT_PERIOD

    def applyTick(self, instance):
        if not isLiving(instance.entityId):
            return
        _state.sources.append(instance.entityId)
        hurt(instance.entityId, Radiation.damageFor(instance.amplifier))

    def attributeModifiers(self, amplifier):
        return [(_enum.AttrType.SPEED, Radiation.SPEED_MODIFIER_ID, Radiation.speedModifier(amplifier),
                 _enum.AttributeModifierOperation.OperationMultiplyTotal)]


class IodineEffect(StatusEffect):

    identifier = Radiation.IODINE


def register(_ctx):
    for effect in (RadiationEffect(), IodineEffect()):
        result = registerEffect(effect)
        if not result.get("ok"):
            raise RuntimeError("registerEffect %s: %s" % (effect.identifier, result.get("error")))
    listenServerEvent("OnSimTickServerEvent", _onTick)
    listenServerEvent("DamageEvent", _onDamage)
    listenServerEvent("EntityPickupItemServerEvent", _onPickup)
    listenServerEvent("AddEntityServerEvent", _onEntityAdded)
    listenServerEvent("PlayerDieEvent", _onPlayerDied)
    listenServerEvent("PlayerRespawnEvent", _onPlayerRespawning)
    listenServerEvent("PlayerRespawnFinishServerEvent", _onPlayerRespawned)
    listenServerEvent("DelServerPlayerEvent", _onPlayerLeft)
    listenServerEvent("OnNewArmorExchangeServerEvent", _onArmorChanged)


def _onArmorChanged(args):
    _resistances.pop(args.get("playerId"), None)


def _onPlayerDied(args):
    _state.contagion.doses.pop(args.get("id"), None)


def _onPlayerRespawning(args):
    _state.contagion.doses.pop(args.get("id"), None)


def _onPlayerRespawned(args):
    _state.contagion.doses.pop(args.get("playerId"), None)


def _onPlayerLeft(args):
    _state.contagion.doses.pop(args.get("id"), None)


def _isPlayer(entityId):
    return compFactory.CreateEngineType(entityId).GetEngineTypeStr() == "minecraft:player"


def resistanceOf(entityId):
    if getEffect(entityId, Radiation.IODINE) is not None:
        return Radiation.IODINE_RESISTANCE
    cached = _resistances.get(entityId)
    if cached is not None and _state.ticks < cached[0]:
        return cached[1]
    itemComp = compFactory.CreateItem(entityId)
    if _isPlayer(entityId):
        armor = [itemComp.GetPlayerItem(_enum.ItemPosType.ARMOR, slot) for slot in range(4)]
    else:
        armor = [itemComp.GetEntityItem(_enum.ItemPosType.ARMOR, slot) for slot in range(4)]
    value = Radiation.resistanceOf(armor)
    _resistances[entityId] = (_state.ticks + Radiation.RESISTANCE_TICKS, value)
    return value


def canBeIrradiated(entityId):
    if not WorldSettings.enabled(Settings.RADIATION):
        return False
    if entityId in _state.spared:
        return False
    name = compFactory.CreateEngineType(entityId).GetEngineTypeStr()
    if not isLiving(entityId) or name in _UNAFFECTED:
        if name:
            _state.spared.add(entityId)
        return False
    if name == "minecraft:player" and compFactory.CreateGame(levelId).GetPlayerGameType(entityId) == _enum.GameType.Spectator:
        return False
    return resistanceOf(entityId) < 1.0


def _alive(entityId):
    return bool(compFactory.CreateGame(levelId).IsEntityAlive(entityId))


def _playerItems(playerId):
    itemComp = compFactory.CreateItem(playerId)
    items = list(itemComp.GetPlayerAllItems(_enum.ItemPosType.INVENTORY) or ())
    items.append(itemComp.GetPlayerItem(_enum.ItemPosType.OFFHAND, 0))
    return items


def _equipment(entityId):
    itemComp = compFactory.CreateItem(entityId)
    items = [itemComp.GetEntityItem(_enum.ItemPosType.ARMOR, slot) for slot in range(4)]
    items.append(itemComp.GetEntityItem(_enum.ItemPosType.CARRIED, 0))
    items.append(itemComp.GetEntityItem(_enum.ItemPosType.OFFHAND, 0))
    return items


def _equipmentDose(entityId):
    if entityId not in _state.equipped:
        return 0.0
    dose = Radiation.inventoryDose(_equipment(entityId))
    if dose <= 0:
        _state.equipped.discard(entityId)
    return dose


def _isMob(entityId):
    return isLiving(entityId) and not _isPlayer(entityId)


def _onPickup(args):
    entityId = args.get("entityId")
    if Radiation.itemDose(args.get("itemDict")) > 0 and _isMob(entityId):
        _state.equipped.add(entityId)


def _onEntityAdded(args):
    entityId = args.get("id")
    if "itemName" not in args and _isMob(entityId) and Radiation.inventoryDose(_equipment(entityId)) > 0:
        _state.equipped.add(entityId)


def contaminate(entityId, dose, ticks):
    _state.contagion.apply(entityId, dose, ticks, _state.ticks)
    irradiate(entityId, _doseOf(entityId, _isPlayer(entityId)))


def _doseOf(entityId, player):
    items = Radiation.inventoryDose(_playerItems(entityId)) if player else _equipmentDose(entityId)
    return items + _state.contagion.doseOf(entityId, _state.ticks) + IrradiatedLand.doseOf(entityId)


def hurt(entityId, damage, tag=Radiation.DAMAGE_TAG, resisted=True):
    if resisted:
        damage *= 1.0 - resistanceOf(entityId)
    if damage > 0:
        compFactory.CreateHurt(entityId).Hurt(damage, _enum.ActorDamageCause.Custom, None, None, False, tag)


def irradiate(entityId, dose):
    if dose > 0 and canBeIrradiated(entityId):
        _applyDose(entityId, dose)


def _applyDose(entityId, dose):
    amplifier = Radiation.amplifierFor(dose * (1.0 - resistanceOf(entityId)))
    if amplifier is None:
        return
    instance = getEffect(entityId, Radiation.RADIATION)
    current = instance.amplifier if instance is not None else None
    remaining = instance.remainingTicks() if instance is not None else None
    if not Radiation.needsRefresh(current, remaining, amplifier):
        return
    if current is not None and current != amplifier:
        removeEffect(entityId, Radiation.RADIATION)
    addEffect(entityId, Radiation.RADIATION, Radiation.EFFECT_TICKS / 20.0, amplifier, True)


def _checkDoses():
    contagion = _state.contagion
    players = list(serverApi.GetPlayerList() or ())
    for playerId in players:
        _check(playerId, True)
    done = set(players)
    for entityId in list(contagion.tracked()) + list(_state.equipped):
        if entityId in done:
            continue
        done.add(entityId)
        if not _alive(entityId):
            contagion.forget(entityId)
            _state.equipped.discard(entityId)
            continue
        _check(entityId, False)


def _checkResidents():
    found = IrradiatedLand.entitiesAt(_state.ticks % Radiation.CHECK_PERIOD)
    if not found:
        return
    handled = set(serverApi.GetPlayerList() or ())
    handled.update(_state.contagion.tracked())
    handled.update(_state.equipped)
    for entityId, dimensionId in found:
        if entityId in handled or entityId in _state.spared:
            continue
        if IrradiatedLand.isIrradiated(entityId, dimensionId):
            irradiate(entityId, IrradiatedLand.DOSE)


def _check(entityId, player):
    if not canBeIrradiated(entityId):
        _state.contagion.pause(entityId, Radiation.CHECK_PERIOD, _state.ticks)
        return
    dose = _doseOf(entityId, player)
    if dose > 0:
        _applyDose(entityId, dose)


def _vicinityBox(entityId):
    foot = compFactory.CreatePos(entityId).GetFootPos()
    if not foot:
        return None
    size = compFactory.CreateCollisionBox(entityId).GetSize() or (0.6, 1.8)
    half = size[0] / 2.0 + Radiation.VICINITY_RANGE
    start = (foot[0] - half, foot[1] - Radiation.VICINITY_RANGE, foot[2] - half)
    end = (foot[0] + half, foot[1] + size[1] + Radiation.VICINITY_RANGE, foot[2] + half)
    return compFactory.CreateDimension(entityId).GetEntityDimensionId(), start, end


def _looseBox(entityId):
    foot = compFactory.CreatePos(entityId).GetFootPos()
    if not foot:
        return None
    size = compFactory.CreateCollisionBox(entityId).GetSize() or (0.6, 1.8)
    side = size[0] + 1.0
    return (foot[0] - side, foot[1] - 1.0, foot[2] - side), (foot[0] + side, foot[1] + size[1] * 2.0 + 1.0, foot[2] + side)


def _mayTouch(looseBox, start, end):
    return looseBox is None or all(looseBox[0][axis] < end[axis] and looseBox[1][axis] > start[axis] for axis in range(3))


def _catchable(targetId, now):
    return targetId not in _state.spared and not _state.contagion.onCooldown(targetId, now) and canBeIrradiated(targetId)


def _contaminateNearby(entityId, dimensionId, start, end, now):
    caught = []
    for targetId in compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, start, end, dimensionId) or ():
        if targetId != entityId and _catchable(targetId, now) and _state.contagion.tryVicinity(targetId, now):
            _applyDose(targetId, _doseOf(targetId, _isPlayer(targetId)))
            caught.append(targetId)
    return caught


def _spread(sources, now):
    groups, seen = {}, set()
    for entityId in sources:
        if entityId in seen:
            continue
        seen.add(entityId)
        box = _vicinityBox(entityId)
        if box is None:
            continue
        dimensionId, start, end = box
        cell = tuple(int(math.floor((start[axis] + end[axis]) / 2.0 / Radiation.VICINITY_GROUP)) for axis in range(3))
        groups.setdefault((dimensionId, cell), []).append((entityId, start, end))
    for (dimensionId, _cell), members in groups.items():
        if len(members) == 1:
            entityId, start, end = members[0]
            _contaminateNearby(entityId, dimensionId, start, end, now)
        else:
            _spreadGroup(dimensionId, members, now)


def _spreadGroup(dimensionId, members, now):
    low = tuple(min(start[axis] for _entityId, start, _end in members) for axis in range(3))
    high = tuple(max(end[axis] for _entityId, _start, end in members) for axis in range(3))
    nearby = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, high, dimensionId) or ()
    waiting = dict((targetId, _looseBox(targetId)) for targetId in nearby if _catchable(targetId, now))
    for entityId, start, end in members:
        if not waiting:
            return
        if any(targetId != entityId and _mayTouch(box, start, end) for targetId, box in waiting.items()):
            for targetId in _contaminateNearby(entityId, dimensionId, start, end, now):
                waiting.pop(targetId, None)


def _onTick(*_args):
    now = _state.ticks
    _state.ticks = now + 1
    if _state.sources:
        sources, _state.sources = _state.sources, []
        _spread(sources, now)
    if _state.ticks % Radiation.CHECK_PERIOD == 0:
        _checkDoses()
    _checkResidents()
    if _state.ticks % _PRUNE_PERIOD == 0:
        _state.contagion.prune(_state.ticks)
        _state.spared.clear()
        _resistances.clear()


def _onDamage(args):
    if args.get("cause") != _ENTITY_ATTACK:
        return
    source = args.get("srcId")
    if not source or source == "-1":
        return
    instance = getEffect(source, Radiation.RADIATION)
    if instance is not None:
        args["damage"] = float(args.get("damage", 0) or 0) * Radiation.attackMultiplier(instance.amplifier)
