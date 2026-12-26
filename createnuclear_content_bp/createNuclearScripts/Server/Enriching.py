# -*- coding: utf-8 -*-

import random

from ..CreateSDK.Log import diagnostic
from ..CreateSDK.WorldFx import playWorldSound
from ..CreateSDK.Wrench import mayBuild
from ..QuModLibs.Server import levelId, serverApi
from ..Shared.Enriching import CAMPFIRE, CAMPFIRE_LIT_AUX, DIRECTIONS, FIRE, LIT, FireExposure
from .EventListen import listenServerEvent
from .Living import isLiving
from .Radiation import contaminate
from .UseCooldown import cooledDown

compFactory = serverApi.GetEngineCompFactory()
_enum = serverApi.GetMinecraftEnum()
_random = random.Random()
_MOB = _enum.EntityType.Mob
BOOTS_SLOT = 3
SOUL_SOIL = "createnuclear:enriched_soul_soil"
VANILLA_FIRES = frozenset(("minecraft:fire", "minecraft:soul_fire"))
VANILLA_CAMPFIRES = frozenset(("minecraft:campfire", "minecraft:soul_campfire"))
FIRE_DAMAGE = 3
BURN_SECONDS = 8
CAMPFIRE_DOSE = 5.0
CAMPFIRE_DOSE_TICKS = 100
FLINT_AND_STEEL = "minecraft:flint_and_steel"
THROWN_POTIONS = ("minecraft:splash_potion", "minecraft:lingering_potion")
WATER_POTION_AUX = 0
FACE_OFFSETS = {0: (0, -1, 0), 1: (0, 1, 0), 2: (0, 0, -1), 3: (0, 0, 1), 4: (-1, 0, 0), 5: (1, 0, 0)}
HORIZONTAL_OFFSETS = ((0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0))
FIRE_CHARGE = "minecraft:fire_charge"
HEAT_NONE = -1
HEAT_PASSIVE = 0
_exposure = FireExposure()
_ticks = [0]
_PRUNE_PERIOD = 600


def register(ctx):
    _checkLitAux()
    if ctx.hasCapability("heat_sources"):
        for name, provider in ((CAMPFIRE, _campfireHeat), (FIRE, _fireHeat)):
            result = ctx.ext.registerHeatSource(name, provider)
            if not result.get("ok"):
                diagnostic("registerHeatSource %s failed: %s" % (name, result.get("error")))
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)
    listenServerEvent("OnEntityInsideBlockServerEvent", _onEntityInside)
    listenServerEvent("ProjectileDoHitEffectEvent", _onProjectileHit)
    listenServerEvent("ItemUseOnAfterServerEvent", _onItemUsedOn)
    listenServerEvent("ServerItemUseOnEvent", _onIgnite)
    listenServerEvent("PistonActionServerEvent", _onPiston)
    listenServerEvent("OnSimTickServerEvent", _onTick)


def _onTick(*_args):
    _ticks[0] += 1
    if _ticks[0] % _PRUNE_PERIOD == 0:
        _exposure.prune(_ticks[0])


def _checkLitAux():
    blockState = compFactory.CreateBlockState(levelId)
    actual = frozenset(blockState.GetBlockAuxValueFromStates(CAMPFIRE, {LIT: True, "minecraft:cardinal_direction": facing})
                       for facing in DIRECTIONS)
    if actual != CAMPFIRE_LIT_AUX:
        diagnostic("enriching campfire lit aux %s != Shared.Enriching.CAMPFIRE_LIT_AUX %s"
                   % (sorted(actual), sorted(CAMPFIRE_LIT_AUX)))


def _later(fn, *args):
    compFactory.CreateGame(levelId).AddTimer(0.0, fn, *args)


def _setBlock(pos, name, dimensionId, expected):
    blockInfo = compFactory.CreateBlockInfo(levelId)
    current = (blockInfo.GetBlockNew(pos, dimensionId) or {}).get("name")
    if current in expected:
        blockInfo.SetBlockNew(pos, {"name": name, "aux": 0}, 0, dimensionId)


def _campfireHeat(_blockPos, _dimensionId, _blockName, blockStates):
    lit = True if blockStates is None else bool(blockStates.get(LIT, True))
    return HEAT_PASSIVE if lit else HEAT_NONE


def _fireHeat(_blockPos, _dimensionId, _blockName, _blockStates):
    return HEAT_PASSIVE


def _campfireLit(pos, dimensionId):
    states = compFactory.CreateBlockState(levelId).GetBlockStates(pos, dimensionId)
    return None if not states or LIT not in states else bool(states[LIT])


def _setState(pos, dimensionId, name, value):
    blockState = compFactory.CreateBlockState(levelId)
    states = blockState.GetBlockStates(pos, dimensionId)
    if not states or name not in states or bool(states[name]) == value:
        return False
    states[name] = value
    blockState.SetBlockStates(pos, states, dimensionId)
    return True


def _setCampfireLit(pos, dimensionId, lit):
    return _setState(pos, dimensionId, LIT, lit)


def _wet(pos, dimensionId):
    liquid = compFactory.CreateBlockInfo(levelId).GetLiquidBlock(pos, dimensionId) or {}
    return "water" in (liquid.get("name") or "")


def _douseIfWet(pos, dimensionId):
    if _campfireLit(pos, dimensionId) and _wet(pos, dimensionId):
        _setCampfireLit(pos, dimensionId, False)
        playWorldSound("random.fizz", (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5), dimensionId, 1.0, 1.0)


def _onNeighborChanged(args):
    name = args.get("blockName")
    if name not in (SOUL_SOIL, FIRE, CAMPFIRE):
        return
    pos = (args["posX"], args["posY"], args["posZ"])
    neighbor = (args["neighborPosX"], args["neighborPosY"], args["neighborPosZ"])
    dimensionId = args.get("dimensionId", 0)
    if name == SOUL_SOIL and neighbor == (pos[0], pos[1] + 1, pos[2]) and args.get("toBlockName") in VANILLA_FIRES:
        _later(_setBlock, neighbor, FIRE, dimensionId, VANILLA_FIRES)
    elif name == FIRE and neighbor == (pos[0], pos[1] - 1, pos[2]) and args.get("toBlockName") == "minecraft:air":
        _later(_setBlock, pos, "minecraft:air", dimensionId, (FIRE,))
    elif name == CAMPFIRE:
        _later(_douseIfWet, pos, dimensionId)


def _onItemUsedOn(args):
    if args.get("blockName") == CAMPFIRE:
        _later(_douseIfWet, (args["x"], args["y"], args["z"]), args.get("dimensionId", 0))


def _onIgnite(args):
    item = (args.get("itemDict") or {}).get("newItemName")
    if args.get("blockName") != CAMPFIRE or item not in (FLINT_AND_STEEL, FIRE_CHARGE):
        return
    pos, dimensionId = (args["x"], args["y"], args["z"]), args.get("dimensionId", 0)
    playerId = args["entityId"]
    if _campfireLit(pos, dimensionId) is not False or _wet(pos, dimensionId) or not mayBuild(serverApi, playerId):
        return
    args["ret"] = True
    if not cooledDown(playerId):
        return
    _setCampfireLit(pos, dimensionId, True)
    center = (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5)
    if item == FLINT_AND_STEEL:
        playWorldSound("fire.ignite", center, dimensionId, 1.0, _random.random() * 0.4 + 0.8)
    else:
        playWorldSound("mob.ghast.fireball", center, dimensionId, 1.0, (_random.random() - _random.random()) * 0.2 + 1.0)
    if compFactory.CreateGame(levelId).GetPlayerGameType(playerId) != _enum.GameType.Creative:
        _spendIgniter(playerId, item, center, dimensionId)


def _spendIgniter(playerId, item, center, dimensionId):
    itemComp = compFactory.CreateItem(playerId)
    slot = itemComp.GetSelectSlotId()
    held = itemComp.GetPlayerItem(_enum.ItemPosType.CARRIED, 0, True) or {}
    if item == FIRE_CHARGE:
        itemComp.SetInvItemNum(slot, max(0, int(held.get("count") or 1) - 1))
        return
    if _random.randint(0, _enchantLevel(held, _enum.EnchantType.MiningDurability)):
        return
    durability = itemComp.GetItemDurability(_enum.ItemPosType.INVENTORY, slot)
    if durability is not None and durability > 1:
        itemComp.SetItemDurability(_enum.ItemPosType.INVENTORY, slot, durability - 1)
        return
    itemComp.SetInvItemNum(slot, 0)
    playWorldSound("random.break", center, dimensionId, 1.0, 1.0)


def _onEntityInside(args):
    name = args.get("blockName")
    entityId = args.get("entityId")
    if not entityId or name not in (FIRE, CAMPFIRE):
        return
    if name == CAMPFIRE:
        dimensionId = compFactory.CreateDimension(entityId).GetEntityDimensionId()
        if not _campfireLit((args["blockX"], args["blockY"], args["blockZ"]), dimensionId):
            return
    touchLitBlock(name, entityId)


def touchLitBlock(name, entityId):
    """Shared after the caller has verified the lit cell in its own block space."""
    if name not in (FIRE, CAMPFIRE):
        return
    engineType = compFactory.CreateEngineType(entityId)
    player = engineType.GetEngineTypeStr() == "minecraft:player"
    if player:
        if compFactory.CreateGame(levelId).GetPlayerGameType(entityId) == _enum.GameType.Spectator:
            return
    elif not isLiving(entityId) and (name == CAMPFIRE or (engineType.GetEngineType() or 0) & _MOB):
        return
    if name == FIRE:
        if not player or _exposure.burns(entityId, _ticks[0]):
            compFactory.CreateAttr(entityId).SetEntityOnFire(BURN_SECONDS)
        compFactory.CreateHurt(entityId).Hurt(FIRE_DAMAGE, "fire", None, None, False)
        return
    if not _hasFrostWalker(entityId):
        contaminate(entityId, CAMPFIRE_DOSE, CAMPFIRE_DOSE_TICKS)


def _enchantLevel(item, enchantId):
    return next((int(enchant[1]) for enchant in item.get("enchantData") or () if enchant[0] == enchantId), 0)


def _hasFrostWalker(entityId):
    boots = compFactory.CreateItem(entityId).GetEntityItem(_enum.ItemPosType.ARMOR, BOOTS_SLOT, True) or {}
    return _enchantLevel(boots, _enum.EnchantType.FrostWalker) > 0


def _onPiston(args):
    dimensionId = args.get("dimensionId", 0)
    blockInfo = compFactory.CreateBlockInfo(levelId)
    fires = []
    for pos in list(args.get("blockList") or ()) + list(args.get("breakBlockList") or ()):
        name = (blockInfo.GetBlockNew(tuple(pos), dimensionId) or {}).get("name")
        if name == CAMPFIRE:
            args["cancel"] = True
            return
        if name == FIRE:
            fires.append(tuple(pos))
    if args.get("action") == "expanding":
        for pos in fires:
            blockInfo.SetBlockNew(pos, {"name": "minecraft:air", "aux": 0}, 0, dimensionId)


def _onProjectileHit(args):
    if args.get("hitTargetType") != "BLOCK":
        return
    projectileId = args.get("id")
    pos = (args.get("blockPosX"), args.get("blockPosY"), args.get("blockPosZ"))
    if not projectileId or None in pos:
        return
    dimensionId = compFactory.CreateDimension(projectileId).GetEntityDimensionId()
    if compFactory.CreateEngineType(projectileId).GetEngineTypeStr() in THROWN_POTIONS:
        if compFactory.CreateAuxValue(projectileId).GetAuxValue() == WATER_POTION_AUX:
            _dowseAround(pos, args.get("hitFace"), dimensionId)
        return
    if (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dimensionId) or {}).get("name") != CAMPFIRE:
        return
    if _campfireLit(pos, dimensionId) is False and not _wet(pos, dimensionId) \
            and compFactory.CreateAttr(projectileId).IsEntityOnFire():
        _setCampfireLit(pos, dimensionId, True)


def _dowseAround(pos, face, dimensionId):
    offset = FACE_OFFSETS.get(face, (0, 1, 0))
    outside = (pos[0] + offset[0], pos[1] + offset[1], pos[2] + offset[2])
    for cell in [outside, tuple(pos)] + [(outside[0] + dx, outside[1], outside[2] + dz) for dx, _dy, dz in HORIZONTAL_OFFSETS]:
        _dowse(cell, dimensionId)


def _dowse(pos, dimensionId, vanilla=False):
    blockInfo = compFactory.CreateBlockInfo(levelId)
    name = (blockInfo.GetBlockNew(pos, dimensionId) or {}).get("name") or ""
    center = (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5)
    if name == FIRE or vanilla and name in VANILLA_FIRES:
        blockInfo.SetBlockNew(pos, {"name": "minecraft:air", "aux": 0}, 0, dimensionId)
    elif name == CAMPFIRE and _setCampfireLit(pos, dimensionId, False) \
            or vanilla and name in VANILLA_CAMPFIRES and _setState(pos, dimensionId, "extinguished", True):
        playWorldSound("random.fizz", center, dimensionId, 0.5, 2.6 + (_random.random() - _random.random()) * 0.8)
    elif vanilla and name.startswith("minecraft:") and name.endswith(("candle", "candle_cake")) \
            and _setState(pos, dimensionId, "lit", False):
        playWorldSound("extinguish.candle", center, dimensionId, 1.0, 1.0)


def dowseArea(low, high, dimensionId):
    for x in range(low[0], high[0] + 1):
        for y in range(low[1], high[1] + 1):
            for z in range(low[2], high[2] + 1):
                _dowse((x, y, z), dimensionId, True)
