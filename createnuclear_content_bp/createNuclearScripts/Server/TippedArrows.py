# -*- coding: utf-8 -*-

from ..CreateSDK.WorldFx import playWorldSound
from ..QuModLibs.Server import Call, DestroyEntity, levelId, serverApi
from ..Shared import Potions, TippedArrows
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_enum = serverApi.GetMinecraftEnum()
_POS = _enum.ItemPosType
_CREATIVE = _enum.GameType.Creative
_PROJECTILE = "projectile"
PICKUP_RETRY_FRAMES = 30
DISPENSER_REACH = 1.6
_DISPENSERS = ("minecraft:dispenser",)
_pending = set()
_shots = {}
_taken = set()
_tips = {}
_dispensed = []
_orphans = []
_clearing = []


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


def tips(potion):
    if potion not in _tips:
        info = compFactory.CreateItem(levelId).GetItemBasicInfo(TippedArrows.itemName(potion), 0) or {}
        _tips[potion] = "§f%s\n%s" % (info.get("itemName") or "", info.get("customTips") or "")
    return _tips[potion]


def stack(potion, toVanilla, count):
    if toVanilla:
        return {"newItemName": TippedArrows.VANILLA_ARROW, "newAuxValue": 0, "count": count,
                "extraId": TippedArrows.mark(potion), "customTips": tips(potion)}
    return {"newItemName": TippedArrows.itemName(potion), "newAuxValue": 0, "count": count}


def _schedule(playerId):
    if playerId and playerId not in _pending:
        _pending.add(playerId)
        _game().AddTimer(0.0, _normalize, playerId)


def _holdsLauncher(itemComp):
    return (itemComp.GetPlayerItem(_POS.CARRIED, 0) or {}).get("newItemName") in TippedArrows.LAUNCHERS


def _normalize(playerId):
    _pending.discard(playerId)
    itemComp = compFactory.CreateItem(playerId)
    toVanilla = _holdsLauncher(itemComp)
    changes = {}
    for slot, item in enumerate(itemComp.GetPlayerAllItems(_POS.INVENTORY, True) or ()):
        swap = TippedArrows.converted(item, toVanilla)
        if swap:
            changes[(_POS.INVENTORY, slot)] = stack(swap[0], swap[1], int(item.get("count") or 1))
    offhand = itemComp.GetPlayerItem(_POS.OFFHAND, 0, True)
    swap = TippedArrows.converted(offhand, toVanilla)
    if swap:
        changes[(_POS.OFFHAND, 0)] = stack(swap[0], swap[1], int(offhand.get("count") or 1))
    if changes:
        itemComp.SetPlayerAllItems(changes)


def _isTipped(item):
    name = (item or {}).get("newItemName")
    return name in TippedArrows.ARROWS or (name == TippedArrows.VANILLA_ARROW and
                                           TippedArrows.markedPotion((item or {}).get("extraId")) is not None)


def _onTippedCarried(args):
    _schedule(args.get("playerId"))


def _onTippedOffhand(args):
    _schedule(args.get("playerId"))


def _onTippedInventory(args):
    if _isTipped(args.get("newItemDict")):
        _schedule(args.get("playerId"))


def _onTippedPlayerJoined(args):
    _schedule(args.get("id"))


def _potionOf(arrowId):
    if not arrowId:
        return None
    potion = _shots.get(arrowId)
    if potion is None:
        potion = compFactory.CreateExtraData(arrowId).GetExtraData(TippedArrows.ARROW_KEY) or None
        if potion not in Potions.POTIONS:
            return None
        _shots[arrowId] = potion
    return potion


def _markArrow(arrowId, potion):
    _shots[arrowId] = potion
    compFactory.CreateExtraData(arrowId).SetExtraData(TippedArrows.ARROW_KEY, potion)
    dimensionId = compFactory.CreateDimension(arrowId).GetEntityDimensionId()
    effect = Potions.POTIONS[potion][0].split(":", 1)[1]
    for playerId in serverApi.GetPlayerList() or ():
        if compFactory.CreateDimension(playerId).GetEntityDimensionId() == dimensionId:
            Call(playerId, TippedArrows.TRAIL_RPC, arrowId, effect)


def _bowAmmo(itemComp):
    found = TippedArrows.firstAmmo(itemComp.GetPlayerItem(_POS.OFFHAND, 0, True),
                                   itemComp.GetPlayerAllItems(_POS.INVENTORY, True) or [])
    if found is None:
        return None
    where, slot, item = found
    return (_POS.OFFHAND if where == "offhand" else _POS.INVENTORY, slot, item)


def _onArrowAdded(args):
    if args.get("engineTypeStr") != TippedArrows.VANILLA_ARROW:
        return
    arrowId = args.get("id")
    source = compFactory.CreateBulletAttributes(arrowId).GetSourceEntityId()
    if source and source in (serverApi.GetPlayerList() or ()):
        _playerShot(arrowId, source)
    else:
        pos = compFactory.CreatePos(arrowId).GetFootPos()
        if pos:
            _orphans.append((arrowId, compFactory.CreateDimension(arrowId).GetEntityDimensionId(), pos))
            _matchDispensed()


def _playerShot(arrowId, playerId):
    itemComp = compFactory.CreateItem(playerId)
    launcher = itemComp.GetPlayerItem(_POS.CARRIED, 0, True) or {}
    name = launcher.get("newItemName")
    if name == "minecraft:crossbow":
        potion = TippedArrows.chargedPotion(launcher)
        if potion:
            _markArrow(arrowId, potion)
        return
    if name != "minecraft:bow":
        return
    ammo = _bowAmmo(itemComp)
    potion = TippedArrows.markedPotion((ammo[2] or {}).get("extraId")) if ammo else None
    if potion is None:
        return
    _markArrow(arrowId, potion)
    if _game().GetPlayerGameType(playerId) != _CREATIVE:
        _game().AddTimer(0.0, _consumeIfKept, playerId, ammo[0], ammo[1], int(ammo[2].get("count") or 1))


def _consumeIfKept(playerId, posType, slot, countBefore):
    itemComp = compFactory.CreateItem(playerId)
    item = itemComp.GetPlayerItem(posType, slot, True) or {}
    if TippedArrows.markedPotion(item.get("extraId")) is None or int(item.get("count") or 0) != countBefore:
        return
    if countBefore > 1:
        item["count"] = countBefore - 1
        itemComp.SetPlayerAllItems({(posType, slot): item})
    else:
        itemComp.SetPlayerAllItems({(posType, slot): {"newItemName": "minecraft:air", "newAuxValue": 0, "count": 0}})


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
    pos = args.get("pos")
    dimensionId = args.get("dimensionId")
    if pos is None or dimensionId is None:
        return
    pos = tuple(pos)
    blockName = (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dimensionId) or {}).get("name")
    if blockName not in _DISPENSERS:
        return
    old, new = args.get("oldItemDict") or {}, args.get("newItemDict") or {}
    name = new.get("newItemName")
    if name in TippedArrows.ARROWS:
        _game().AddTimer(0.0, _convertSlot, args.get("slot"), pos, dimensionId)
        return
    potion = TippedArrows.markedPotion(old.get("extraId"))
    if potion and int(new.get("count") or 0) < int(old.get("count") or 0):
        center = (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5)
        _dispensed.append((dimensionId, center, potion))
        _matchDispensed()


def _convertSlot(slot, pos, dimensionId):
    itemComp = compFactory.CreateItem(levelId)
    item = itemComp.GetContainerItem(pos, slot, dimensionId, True) or {}
    potion = TippedArrows.ARROWS.get(item.get("newItemName"))
    if potion is not None:
        itemComp.SpawnItemToContainer(stack(potion, True, int(item.get("count") or 1)), slot, pos, dimensionId)


def _matchDispensed():
    for entry in list(_dispensed):
        dimensionId, center, potion = entry
        for orphan in _orphans:
            arrowId, arrowDimension, pos = orphan
            if arrowDimension == dimensionId and sum((a - b) ** 2 for a, b in zip(pos, center)) <= DISPENSER_REACH ** 2:
                _orphans.remove(orphan)
                _dispensed.remove(entry)
                _markArrow(arrowId, potion)
                break
    if (_dispensed or _orphans) and not _clearing:
        _clearing.append(True)
        _game().AddTimer(0.0, _clearDispensed)


def _clearDispensed():
    del _dispensed[:]
    del _orphans[:]
    del _clearing[:]
