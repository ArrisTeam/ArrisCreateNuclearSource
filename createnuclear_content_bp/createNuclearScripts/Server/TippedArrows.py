# -*- coding: utf-8 -*-

from ..CreateSDK.WorldFx import playWorldSound
from ..QuModLibs.Server import Call, DestroyEntity, levelId, serverApi
from ..Shared import Dispensers, Potions, TippedArrows
from . import DispenseBehaviors
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_enum = serverApi.GetMinecraftEnum()
_POS = _enum.ItemPosType
_CREATIVE = _enum.GameType.Creative
_DISPENSER = _enum.ContainerType.DISPENSER
_PROJECTILE = "projectile"
PICKUP_RETRY_FRAMES = 30
MUZZLE_REACH = 0.9
DISPENSER_SLOTS = 9
STACK_SIZE = 64
_REMEMBERED = 4096
_pending = set()
_shots = {}
_taken = set()
_tips = {}
_spent = []
_orphans = []


def register(_ctx):
    listenServerEvent("OnCarriedNewItemChangedServerEvent", _onTippedCarried)
    listenServerEvent("OnOffhandItemChangedServerEvent", _onTippedOffhand)
    listenServerEvent("InventoryItemChangedServerEvent", _onTippedInventory)
    listenServerEvent("AddServerPlayerEvent", _onTippedPlayerJoined)
    listenServerEvent("AddEntityServerEvent", _onArrowAdded)
    listenServerEvent("ActuallyHurtServerEvent", _onArrowHurt)
    listenServerEvent("PlayerPickupArrowServerEvent", _onArrowPickup)
    listenServerEvent("EntityRemoveEvent", _onArrowRemoved)
    listenServerEvent("ContainerItemChangedServerEvent", _onTippedContainer)


def _game():
    return compFactory.CreateGame(levelId)


def tips(potion, name=None):
    if potion not in _tips:
        info = compFactory.CreateItem(levelId).GetItemBasicInfo(TippedArrows.itemName(potion), 0) or {}
        _tips[potion] = (info.get("itemName") or "", info.get("customTips") or "")
    itemName, lines = _tips[potion]
    return "§f%s\n%s" % ("§o%s§r" % name.replace("%", "%%") if name else itemName, lines)


def stack(potion, toVanilla, count, name=None):
    if toVanilla:
        item = {"newItemName": TippedArrows.VANILLA_ARROW, "newAuxValue": 0, "count": count,
                "extraId": TippedArrows.mark(potion), "customTips": tips(potion, name)}
    else:
        item = {"newItemName": TippedArrows.itemName(potion), "newAuxValue": 0, "count": count}
    if name:
        item["userData"] = TippedArrows.nameTag(name)
    return item


def _schedule(playerId):
    if playerId and playerId not in _pending:
        _pending.add(playerId)
        _game().AddTimer(0.0, _normalize, playerId)


def _holdsLauncher(itemComp):
    return (itemComp.GetPlayerItem(_POS.CARRIED, 0) or {}).get("newItemName") in TippedArrows.LAUNCHERS


def _carriedStacks(itemComp):
    stacks = [(_POS.OFFHAND, 0, itemComp.GetPlayerItem(_POS.OFFHAND, 0, True))]
    stacks.extend((_POS.INVENTORY, slot, item) for slot, item in enumerate(itemComp.GetPlayerAllItems(_POS.INVENTORY, True) or ()))
    return [entry for entry in stacks if entry[2]]


def _normalize(playerId):
    _pending.discard(playerId)
    itemComp = compFactory.CreateItem(playerId)
    toVanilla = _holdsLauncher(itemComp)
    changes = {}
    for posType, slot, item in _carriedStacks(itemComp):
        swap = TippedArrows.converted(item, toVanilla)
        if swap:
            changes[(posType, slot)] = stack(swap[0], swap[1], int(item.get("count") or 1), TippedArrows.customName(item))
    if changes:
        itemComp.SetPlayerAllItems(changes)


def _onTippedCarried(args):
    _schedule(args.get("playerId"))


def _onTippedOffhand(args):
    _schedule(args.get("playerId"))


def _onTippedInventory(args):
    if TippedArrows.potionOf(args.get("newItemDict")):
        _schedule(args.get("playerId"))


def _onTippedPlayerJoined(args):
    _schedule(args.get("id"))


def _recordOf(arrowId):
    return compFactory.CreateExtraData(arrowId).GetExtraData(TippedArrows.ARROW_KEY) or None


def _remember(arrowId, potion):
    if len(_shots) >= _REMEMBERED:
        _shots.clear()
    _shots[arrowId] = potion


def _potionOf(arrowId):
    if not arrowId:
        return None
    potion = _shots.get(arrowId)
    if potion is None:
        potion = _recordOf(arrowId)
        if potion not in Potions.POTIONS:
            return None
        _remember(arrowId, potion)
    return potion


def _markArrow(arrowId, potion):
    _remember(arrowId, potion)
    compFactory.CreateExtraData(arrowId).SetExtraData(TippedArrows.ARROW_KEY, potion)
    _announce(arrowId, potion)


def _announce(arrowId, potion):
    dimensionId = compFactory.CreateDimension(arrowId).GetEntityDimensionId()
    effect = Potions.POTIONS[potion][0].split(":", 1)[1]
    for playerId in serverApi.GetPlayerList() or ():
        if compFactory.CreateDimension(playerId).GetEntityDimensionId() == dimensionId:
            Call(playerId, TippedArrows.TRAIL_RPC, arrowId, effect)


def _onArrowAdded(args):
    if args.get("engineTypeStr") != TippedArrows.VANILLA_ARROW:
        return
    arrowId = args.get("id")
    if _recordOf(arrowId) is not None:
        potion = _potionOf(arrowId)
        if potion:
            _announce(arrowId, potion)
        return
    pos = _spawnPos(args)
    source = compFactory.CreateBulletAttributes(arrowId).GetSourceEntityId()
    if source and source in (serverApi.GetPlayerList() or ()):
        if _beforeEyes(source, pos):
            _playerShot(arrowId, source)
    elif pos:
        if not _orphans:
            _game().AddTimer(0.0, _forgetOrphans)
        _orphans.append((arrowId, compFactory.CreateDimension(arrowId).GetEntityDimensionId(), pos))


def _forgetOrphans():
    del _orphans[:]


def _spawnPos(args):
    pos = (args.get("posX"), args.get("posY"), args.get("posZ"))
    return compFactory.CreatePos(args.get("id")).GetFootPos() if None in pos else pos


def _beforeEyes(playerId, pos):
    foot = compFactory.CreatePos(playerId).GetFootPos()
    if not foot or not pos:
        return True
    return Dispensers.distanceSq(pos, (foot[0], foot[1] + TippedArrows.EYE_HEIGHT, foot[2])) <= TippedArrows.SHOT_REACH ** 2


def _bowAmmo(itemComp):
    offhand = itemComp.GetPlayerItem(_POS.OFFHAND, 0, True)
    inventory = itemComp.GetPlayerAllItems(_POS.INVENTORY, True) or []
    ammo = TippedArrows.firstAmmo(offhand, inventory)
    potion = TippedArrows.potionOf(ammo[2]) if ammo else None
    return potion, TippedArrows.countOf(potion, [offhand] + list(inventory)) if potion else 0


def _playerShot(arrowId, playerId):
    itemComp = compFactory.CreateItem(playerId)
    launcher = itemComp.GetPlayerItem(_POS.CARRIED, 0, True) or {}
    name = launcher.get("newItemName")
    potion, held = None, 0
    if name == "minecraft:crossbow":
        potion = TippedArrows.chargedPotion(launcher)
    elif name == "minecraft:bow":
        potion, held = _bowAmmo(itemComp)
    if potion is None:
        compFactory.CreateExtraData(arrowId).SetExtraData(TippedArrows.ARROW_KEY, TippedArrows.PLAIN)
        return
    _markArrow(arrowId, potion)
    if name == "minecraft:bow" and _game().GetPlayerGameType(playerId) != _CREATIVE:
        entry = [playerId, potion, held]
        _spent.append(entry)
        _game().AddTimer(0.0, _consumeIfKept, entry)


def _consumeIfKept(entry):
    _spent.remove(entry)
    playerId, potion, before = entry
    itemComp = compFactory.CreateItem(playerId)
    stacks = [found for found in _carriedStacks(itemComp) if TippedArrows.potionOf(found[2]) == potion]
    if not stacks or TippedArrows.countOf(potion, [found[2] for found in stacks]) != before:
        return
    posType, slot, item = stacks[0]
    count = int(item.get("count") or 1) - 1
    itemComp.SetPlayerAllItems({(posType, slot): dict(item, count=count) if count > 0 else
                                {"newItemName": "minecraft:air", "newAuxValue": 0, "count": 0}})


def _onArrowHurt(args):
    arrowId = args.get("projectileId")
    if not arrowId and args.get("cause") == _PROJECTILE:
        arrowId = args.get("srcId")
    potion = _potionOf(arrowId)
    entityId = args.get("entityId")
    if potion is None or not entityId:
        return
    effect, ticks, amplifier = Potions.POTIONS[potion]
    compFactory.CreateEffect(entityId).AddEffectToEntity(effect, TippedArrows.effectTicks(ticks) / 20.0, amplifier, True)


def _onArrowPickup(args):
    arrowId = args.get("arrowId")
    playerId = args.get("playerId")
    if arrowId in _taken:
        args["cancel"] = True
        return
    potion = _potionOf(arrowId)
    if potion is None or not playerId:
        return
    args["cancel"] = True
    itemComp = compFactory.CreateItem(playerId)
    if itemComp.SpawnItemToPlayerInv(stack(potion, _holdsLauncher(itemComp), 1), playerId):
        for entry in _spent:
            if entry[0] == playerId and entry[1] == potion:
                entry[2] += 1
        _shots.pop(arrowId, None)
        _taken.add(arrowId)
        DestroyEntity(arrowId)
        pos = compFactory.CreatePos(playerId).GetFootPos()
        if pos:
            playWorldSound("random.pop", pos, compFactory.CreateDimension(playerId).GetEntityDimensionId(), 0.2, 1.4)
    else:
        args["pickupDelay"] = PICKUP_RETRY_FRAMES


def _onArrowRemoved(args):
    _shots.pop(args.get("id"), None)
    _taken.discard(args.get("id"))


def _onTippedContainer(args):
    pos, dimensionId = args.get("pos"), args.get("dimensionId")
    if args.get("containerType") != _DISPENSER or pos is None or dimensionId is None:
        return
    pos, old, new = tuple(pos), args.get("oldItemDict") or {}, args.get("newItemDict") or {}
    if new.get("newItemName") in TippedArrows.ARROWS:
        _game().AddTimer(0.0, _convertSlot, args.get("slot"), pos, dimensionId)
    elif _orphans and TippedArrows.lostOne(old, new):
        _claimShot(dimensionId, pos, TippedArrows.potionOf(old))


def _convertSlot(slot, pos, dimensionId):
    itemComp = compFactory.CreateItem(levelId)
    item = itemComp.GetContainerItem(pos, slot, dimensionId, True) or {}
    potion = TippedArrows.ARROWS.get(item.get("newItemName"))
    if potion is None:
        return
    arrows = stack(potion, True, int(item.get("count") or 1), TippedArrows.customName(item))
    if arrows["count"] == 1 and _merge(itemComp, arrows, slot, pos, dimensionId):
        return
    itemComp.SpawnItemToContainer(arrows, slot, pos, dimensionId)


def _merge(itemComp, arrows, slot, pos, dimensionId):
    for other in range(DISPENSER_SLOTS):
        held = (itemComp.GetContainerItem(pos, other, dimensionId, True) or {}) if other != slot else {}
        count = int(held.get("count") or 0)
        if TippedArrows.potionOf(held) is None or held.get("extraId") != arrows["extraId"] or count >= STACK_SIZE \
                or TippedArrows.customName(held) != TippedArrows.customName(arrows):
            continue
        itemComp.SpawnItemToContainer({}, slot, pos, dimensionId)
        if itemComp.GetContainerItem(pos, slot, dimensionId):
            return False
        itemComp.SpawnItemToContainer(dict(arrows, count=count + 1), other, pos, dimensionId)
        return int((itemComp.GetContainerItem(pos, other, dimensionId) or {}).get("count") or 0) > count
    return False


def _claimShot(dimensionId, pos, potion):
    facing = DispenseBehaviors.facingOf(pos, dimensionId)
    if facing not in Dispensers.FACING:
        return
    launch = Dispensers.launchPosition(pos, facing)
    for orphan in reversed(_orphans):
        arrowId, arrowDimension, arrowPos = orphan
        if arrowDimension == dimensionId and Dispensers.distanceSq(arrowPos, launch) <= MUZZLE_REACH ** 2:
            _orphans.remove(orphan)
            if potion:
                _markArrow(arrowId, potion)
            return
