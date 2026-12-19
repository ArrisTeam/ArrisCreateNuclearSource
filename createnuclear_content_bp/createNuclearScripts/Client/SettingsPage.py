# -*- coding: utf-8 -*-

from ..CreateSDK import Presence
from ..QuModLibs.Client import AllowCall, Call, clientApi, levelId
from ..Shared import Settings
from .EventListen import listenClientEvent

BRIDGE_NAMESPACE = "createNuclearMain"
BRIDGE_SYSTEM = "SettingsBridge"
BRIDGE_WAIT_TICKS = 90
CONTROL_PREFIX = "createnuclear_"
EFFECTS_RPC = "CreateNuclearNukeEffects"
REQUEST_RPC = "CreateNuclearWorldSettingsRequest"
SET_RPC = "CreateNuclearWorldSettingsSet"
_CONTROL_KEYS = dict((CONTROL_PREFIX + setting.key, setting.key)
                     for group in (Settings.LOCAL, Settings.WORLD) for setting in group.settings)

_attached = {}
_page = {"ticks": 0}
_local = {}
_world = {"values": Settings.WORLD.defaults(), "edit": False, "known": False}


def diagnostic(message):
    print("[createnuclear.settings] " + message)


def register(_ctx):
    listenClientEvent("OnScriptTickClient", _onTick)
    _sendLocal()


def _config():
    return clientApi.GetEngineCompFactory().CreateConfigClient(levelId)


def _localValues():
    values = _local.get("values")
    if values is None:
        values = _local["values"] = Settings.LOCAL.fromStored(_config().GetConfigData(Settings.LOCAL.storageKey, True))
    return values


def localEnabled(key):
    return bool(_localValues()[key])


def _sendLocal():
    Call(EFFECTS_RPC, localEnabled(Settings.NUKE_FLASH), localEnabled(Settings.NUKE_SHAKE))


def _onTick(_args=None):
    _page["ticks"] += 1
    bridge = clientApi.GetSystem(BRIDGE_NAMESPACE, BRIDGE_SYSTEM)
    inst = getattr(bridge, "inst", None)
    if inst is None:
        _attached.clear()
        if bridge is None and _page["ticks"] == BRIDGE_WAIT_TICKS:
            diagnostic("没找到本体作品的 SettingsBridge（本体没装或没加载），设置页上没有原子核动的开关")
        return
    serial = getattr(bridge, "serial", 0)
    if inst is not _attached.get("inst") or serial != _attached.get("serial"):
        _attached["inst"] = inst
        _attached["serial"] = serial
        _build(inst, bridge)


def _build(inst, bridge):
    _world["known"] = False
    inst.Clear()
    addHeader = getattr(bridge, "addHeader", None)
    priority = addHeader(inst, 0) if addHeader is not None else 0
    priority = _addGroup(inst, priority, Settings.LOCAL, _onLocalToggle)
    _addGroup(inst, priority, Settings.WORLD, _onWorldToggle)
    _applyLocal()
    _applyWorld()
    Call(REQUEST_RPC)


def _addGroup(inst, priority, group, callback):
    inst.AddText(key=CONTROL_PREFIX + "hdr_" + group.storageKey.replace(":", "_"), name=group.header, priority=priority)
    for offset, setting in enumerate(group.settings, 1):
        inst.AddToggle(key=CONTROL_PREFIX + setting.key, name=setting.title, callback=callback, priority=priority + offset,
                       default=setting.default)
    return priority + len(group.settings) + 1


def _settingOf(group, control):
    try:
        key = _CONTROL_KEYS.get(control)
    except TypeError:
        return None
    return key if key in group.byKey else None


def _onLocalToggle(control, value):
    key = _settingOf(Settings.LOCAL, control)
    if key is None:
        return
    values = _localValues()
    values[key] = bool(value)
    _config().SetConfigData(Settings.LOCAL.storageKey, Settings.LOCAL.toStored(values), True)
    _sendLocal()


def _onWorldToggle(control, value):
    key = _settingOf(Settings.WORLD, control)
    if key is None or not (_world["known"] and _world["edit"]):
        _applyWorld()
        return
    Call(SET_RPC, key, bool(value))


@AllowCall
def CreateNuclearWorldSettingsState(data):
    if not Presence.isReady("client") or not Settings.isValidPayload(data):
        return
    _world["values"] = dict((Settings.WORLD.settingKey(key), value) for key, value in data["values"].items())
    _world["edit"] = data["edit"]
    _world["known"] = True
    _applyWorld()


def _applyLocal():
    inst = _attached.get("inst")
    if inst is None:
        return
    for setting in Settings.LOCAL.settings:
        inst.SetToggleValue(CONTROL_PREFIX + setting.key, localEnabled(setting.key))


def _applyWorld():
    inst = _attached.get("inst")
    if inst is None:
        return
    locked = not (_world["known"] and _world["edit"])
    for setting in Settings.WORLD.settings:
        control = CONTROL_PREFIX + setting.key
        inst.SetToggleValue(control, bool(_world["values"].get(setting.key, setting.default)))
        inst.SetLockSettingComp(control, locked)
