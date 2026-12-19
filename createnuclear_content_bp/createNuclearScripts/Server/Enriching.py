# -*- coding: utf-8 -*-

import random

from ..CreateSDK.Log import diagnostic
from ..CreateSDK.WorldFx import playWorldSound
from ..QuModLibs.Server import levelId, serverApi
from ..Shared.Enriching import CAMPFIRE, CAMPFIRE_LIT_AUX, DIRECTIONS, LIT
from .Drops import normalizeAux
from .EventListen import listenServerEvent
from .Radiation import contaminate
from .UseCooldown import cooledDown

compFactory = serverApi.GetEngineCompFactory()
_enum = serverApi.GetMinecraftEnum()
_random = random.Random()
_MOB = _enum.EntityType.Mob
BOOTS_SLOT = 3
SOUL_SOIL = "createnuclear:enriched_soul_soil"
FIRE = "createnuclear:enriching_fire"
VANILLA_FIRES = frozenset(("minecraft:fire", "minecraft:soul_fire"))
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
    listenServerEvent("DestroyBlockEvent", _onDestroyBlock)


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


def _setCampfireLit(pos, dimensionId, lit):
    blockState = compFactory.CreateBlockState(levelId)
    states = blockState.GetBlockStates(pos, dimensionId)
    if states and LIT in states and bool(states[LIT]) != lit:
        states[LIT] = lit
        blockState.SetBlockStates(pos, states, dimensionId)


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
    if _campfireLit(pos, dimensionId) is not False or _wet(pos, dimensionId):
        return
    args["ret"] = True
    playerId = args["entityId"]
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
    if item == FIRE_CHARGE:
        held = itemComp.GetPlayerItem(_enum.ItemPosType.CARRIED, 0) or {}
        itemComp.SetInvItemNum(slot, max(0, int(held.get("count") or 1) - 1))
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
    if name == FIRE:
        compFactory.CreateAttr(entityId).SetEntityOnFire(BURN_SECONDS)
        compFactory.CreateHurt(entityId).Hurt(FIRE_DAMAGE, "fire", None, None, False)
        return
    if not (compFactory.CreateEngineType(entityId).GetEngineType() or 0) & _MOB:
        return
    dimensionId = compFactory.CreateDimension(entityId).GetEntityDimensionId()
    if _campfireLit((args["blockX"], args["blockY"], args["blockZ"]), dimensionId) and not _hasFrostWalker(entityId):
        contaminate(entityId, CAMPFIRE_DOSE, CAMPFIRE_DOSE_TICKS)


def _hasFrostWalker(entityId):
    boots = compFactory.CreateItem(entityId).GetEntityItem(_enum.ItemPosType.ARMOR, BOOTS_SLOT, True) or {}
    return any(enchant[0] == _enum.EnchantType.FrostWalker for enchant in boots.get("enchantData") or ())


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


def _dowse(pos, dimensionId):
    name = (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dimensionId) or {}).get("name")
    if name == FIRE:
        compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": "minecraft:air", "aux": 0}, 0, dimensionId)
    elif name == CAMPFIRE and _campfireLit(pos, dimensionId):
        _setCampfireLit(pos, dimensionId, False)
        playWorldSound("random.fizz", (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5), dimensionId, 0.5,
                       2.6 + (_random.random() - _random.random()) * 0.8)


def _onDestroyBlock(args):
    if args.get("fullName") == CAMPFIRE:
        normalizeAux(args, (CAMPFIRE,))
