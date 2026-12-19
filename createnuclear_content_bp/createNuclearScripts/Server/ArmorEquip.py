# -*- coding: utf-8 -*-

import time

from ..CreateSDK.WorldFx import playWorldSound
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Armor
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_SPECTATOR = serverApi.GetMinecraftEnum().GameType.Spectator
EQUIP_SOUND = "armor.equip_netherite"
JOIN_QUIET_SECONDS = 1.0
_joined = {}


def register(_ctx):
    listenServerEvent("AddServerPlayerEvent", _onEquipPlayerJoined)
    listenServerEvent("DelServerPlayerEvent", _onEquipPlayerLeft)
    listenServerEvent("OnNewArmorExchangeServerEvent", _onArmorExchanged)


def _onEquipPlayerJoined(args):
    _joined[args.get("id")] = time.time()


def _onEquipPlayerLeft(args):
    _joined.pop(args.get("id"), None)


ITEM_DATA_KEYS = ("newItemName", "newAuxValue", "durability", "enchantData", "customTips", "userData", "extraId")


def equipsSound(oldItem, newItem):
    oldItem, newItem = oldItem or {}, newItem or {}
    if newItem.get("newItemName") not in Armor.PIECES:
        return False
    return any(oldItem.get(key) != newItem.get(key) for key in ITEM_DATA_KEYS)


def _onArmorExchanged(args):
    playerId = args.get("playerId")
    if not playerId or not equipsSound(args.get("oldArmorDict"), args.get("newArmorDict")):
        return
    if time.time() - _joined.get(playerId, 0.0) < JOIN_QUIET_SECONDS:
        return
    if compFactory.CreateGame(levelId).GetPlayerGameType(playerId) == _SPECTATOR:
        return
    pos = compFactory.CreatePos(playerId).GetFootPos()
    if pos:
        playWorldSound(EQUIP_SOUND, pos, compFactory.CreateDimension(playerId).GetEntityDimensionId(), 1.0, 1.0)
