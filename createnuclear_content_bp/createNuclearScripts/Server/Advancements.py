# -*- coding: utf-8 -*-

from ..CreateSDK.Log import diagnostic
from ..QuModLibs.Server import serverApi
from ..QuModLibs.Systems.Loader.Server import LoaderSystem
from ..Shared import AdvancementNodes, Armor
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_ARMOR = serverApi.GetMinecraftEnum().ItemPosType.ARMOR
API_MODULE = "dolorAdvancementsScripts.Api.Server"
API_SYSTEM = ("dolorAdvancements", "ExtensionApi")
API_READY = "ServerApiReady"
NAMESPACE = "createnuclear:"
ARMOR_PERIOD = 20
TIERS = {5: "t1", 7: "t2", 9: "t3"}
DYE = "dye_anti_radiation_armor"
_api = [None]
_tick = [0]
_pendingOwners = {}
_index = {"item": {}, "eat": {}, "craft": {}, "armor": [], "any": []}


class _Receiver(object):
    def onReady(self, args):
        api = (args or {}).get("api")
        if api is not None and _api[0] is None:
            _attach(api)


_receiver = _Receiver()


def register(_ctx):
    for key, spec in AdvancementNodes.TRIGGERS.items():
        kind = spec[0]
        if kind in ("item", "eat", "craft"):
            for item in spec[1:]:
                _index[kind].setdefault(item, []).append(key)
        elif kind == "armor":
            _index["armor"].append((key, spec[1:]))
        elif kind == "any":
            _index["any"].append(key)
    listenServerEvent("InventoryItemChangedServerEvent", _onInventoryChanged)
    listenServerEvent("PlayerEatFoodServerEvent", _onEat)
    listenServerEvent("CraftItemOutputChangeServerEvent", _onCrafted)
    listenServerEvent("OnSimTickServerEvent", _onTick)
    api = serverApi.ImportModule(API_MODULE)
    if api is not None:
        _attach(api)
    else:
        LoaderSystem.getSystem().ListenForEvent(API_SYSTEM[0], API_SYSTEM[1], API_READY, _receiver, _receiver.onReady)


def _attach(api):
    _api[0] = api
    count = api.registerAdvancements([dict(node) for node in AdvancementNodes.NODES])
    if count != len(AdvancementNodes.NODES):
        diagnostic("advancements: registered %d of %d nodes" % (count, len(AdvancementNodes.NODES)))


def award(playerId, key):
    api = _api[0]
    if api is None or not playerId:
        return
    nodeId = NAMESPACE + key
    if not api.isDone(playerId, nodeId):
        api.addProgress(playerId, nodeId)


def awardOwner(comp, key):
    owner = getattr(comp, "owner", "") if comp is not None else ""
    if owner and owner in (serverApi.GetPlayerList() or ()):
        award(owner, key)


def awardTier(comp):
    if comp is not None and int(comp.size or 0) in TIERS:
        awardOwner(comp, TIERS[int(comp.size)])


def notePlacer(dimensionId, pos, playerId):
    if playerId:
        _pendingOwners[(dimensionId, tuple(pos))] = playerId


def claimOwner(comp, dimensionId, pos):
    playerId = _pendingOwners.pop((dimensionId, tuple(pos)), None)
    if playerId and comp is not None:
        comp.owner = playerId


def _awardAll(playerId, keys):
    for key in keys:
        award(playerId, key)


def _onInventoryChanged(args):
    playerId = args.get("playerId")
    if _api[0] is None or not playerId:
        return
    _awardAll(playerId, _index["any"])
    name = (args.get("newItemDict") or {}).get("newItemName")
    if name:
        _awardAll(playerId, _index["item"].get(Armor.canonical(name), ()))
        if Armor.isDyed(name):
            award(playerId, DYE)


def _onEat(args):
    if _api[0] is not None:
        _awardAll(args.get("playerId"), _index["eat"].get((args.get("itemDict") or {}).get("newItemName"), ()))


def _onCrafted(args):
    if _api[0] is not None:
        _awardAll(args.get("playerId"), _index["craft"].get((args.get("itemDict") or {}).get("newItemName"), ()))


def _onTick(_args=None):
    _tick[0] += 1
    if _api[0] is None or not _index["armor"] or _tick[0] % ARMOR_PERIOD:
        return
    for playerId in serverApi.GetPlayerList() or ():
        itemComp = compFactory.CreateItem(playerId)
        names = tuple((itemComp.GetPlayerItem(_ARMOR, slot) or {}).get("newItemName") for slot in range(4))
        worn = tuple(Armor.canonical(name) for name in names)
        for key, required in _index["armor"]:
            if worn == tuple(required):
                award(playerId, key)
        if any(Armor.isDyed(name) for name in names):
            award(playerId, DYE)
