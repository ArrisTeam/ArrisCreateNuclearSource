# -*- coding: utf-8 -*-

from ..CreateSDK.StatusEffects import StatusEffect, addEffect, getEffect, registerEffect, removeEffect
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Radiation, Settings
from . import IrradiatedLand, WorldSettings
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_enum = serverApi.GetMinecraftEnum()
_ENTITY_ATTACK = "entity_attack"
_PRUNE_PERIOD = 600


class _State(object):
    def __init__(self):
        self.ticks = 0
        self.contagion = Radiation.Contagion()
        self.equipped = set()


_state = _State()
_resistances = {}


class RadiationEffect(StatusEffect):

    identifier = Radiation.RADIATION

    def tickPeriod(self, amplifier):
        return 0

    def applyTick(self, instance):
        entityId = instance.entityId
        if _state.ticks % Radiation.VICINITY_PERIOD == 0:
            _contaminateNearby(entityId)
        hurt(entityId, Radiation.damageFor(instance.amplifier))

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
    listenServerEvent("DelServerPlayerEvent", _onPlayerLeft)


def _onPlayerDied(args):
    _state.contagion.doses.pop(args.get("id"), None)


def _onPlayerLeft(args):
    _state.contagion.doses.pop(args.get("id"), None)


def _isPlayer(entityId):
    return compFactory.CreateEngineType(entityId).GetEngineTypeStr() == "minecraft:player"


def resistanceOf(entityId):
    cached = _resistances.get(entityId)
    if cached is not None and cached[0] == _state.ticks:
        return cached[1]
    if getEffect(entityId, Radiation.IODINE) is not None:
        value = Radiation.IODINE_RESISTANCE
    else:
        itemComp = compFactory.CreateItem(entityId)
        if _isPlayer(entityId):
            armor = [itemComp.GetPlayerItem(_enum.ItemPosType.ARMOR, slot) for slot in range(4)]
        else:
            armor = [itemComp.GetEntityItem(_enum.ItemPosType.ARMOR, slot) for slot in range(4)]
        value = Radiation.resistanceOf(armor)
    _resistances[entityId] = (_state.ticks, value)
    return value


def canBeIrradiated(entityId):
    if not WorldSettings.enabled(Settings.RADIATION):
        return False
    engineType = compFactory.CreateEngineType(entityId)
    if not (engineType.GetEngineType() or 0) & _enum.EntityType.Mob:
        return False
    name = engineType.GetEngineTypeStr()
    if name in Radiation.ENTITY_BLACKLIST or name in Radiation.IMMUNE_ENTITIES:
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
    return bool(entityId) and bool((compFactory.CreateEngineType(entityId).GetEngineType() or 0) & _enum.EntityType.Mob) \
        and not _isPlayer(entityId)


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
    for entityId in IrradiatedLand.residents():
        if entityId not in done:
            irradiate(entityId, IrradiatedLand.DOSE)


def _check(entityId, player):
    if not canBeIrradiated(entityId):
        _state.contagion.pause(entityId, Radiation.CHECK_PERIOD, _state.ticks)
        return
    dose = _doseOf(entityId, player)
    if dose > 0:
        _applyDose(entityId, dose)


def _contaminateNearby(entityId):
    foot = compFactory.CreatePos(entityId).GetFootPos()
    if not foot:
        return
    size = compFactory.CreateCollisionBox(entityId).GetSize() or (0.6, 1.8)
    half = size[0] / 2.0 + Radiation.VICINITY_RANGE
    start = (foot[0] - half, foot[1] - Radiation.VICINITY_RANGE, foot[2] - half)
    end = (foot[0] + half, foot[1] + size[1] + Radiation.VICINITY_RANGE, foot[2] + half)
    dimensionId = compFactory.CreateDimension(entityId).GetEntityDimensionId()
    nearby = compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, start, end, dimensionId) or ()
    contagion, now = _state.contagion, _state.ticks
    for targetId in nearby:
        if targetId == entityId or contagion.onCooldown(targetId, now):
            continue
        if canBeIrradiated(targetId) and contagion.tryVicinity(targetId, now):
            _applyDose(targetId, _doseOf(targetId, _isPlayer(targetId)))


def _onTick(*_args):
    _state.ticks += 1
    if _state.ticks % Radiation.CHECK_PERIOD == 0:
        _checkDoses()
    if _state.ticks % _PRUNE_PERIOD == 0:
        _state.contagion.prune(_state.ticks)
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
