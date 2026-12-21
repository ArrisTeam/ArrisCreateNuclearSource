# -*- coding: utf-8 -*-

import time

from ..CreateSDK import Presence
from ..QuModLibs.Client import clientApi
from ..Shared import HudOverlays
from . import LocalComps
from .EventListen import listenClientEvent

SCREEN_PATH = "/variables_button_mappings_and_controls"
PARENT_PATH = SCREEN_PATH + "/safezone_screen_matrix/inner_matrix/safezone_screen_panel/root_screen_panel/root_panel"
PANEL_PATH = PARENT_PATH + "/createnuclear_overlays"
VISION_PATH = PANEL_PATH + "/irradiated_vision"
HELMET_PATH = PANEL_PATH + "/helmet_vision"
FROST_PATH = PANEL_PATH + "/frost_vision"
INSIDE_GRACE_SECONDS = 0.12
QUERY_SECONDS = 0.1
IDLE_QUERY_SECONDS = 0.5
COVER_SECONDS = 0.5
MAX_STEP_SECONDS = 0.25
FIRST_PERSON = 0
HEAD_SLOT = 0
ARMOR_SLOTS = 4
PROXY = "createNuclearScripts.Client.HudOverlays.CreateNuclearHudOverlayProxy"

_enum = clientApi.GetMinecraftEnum()
_BLOCKED_MODES = (_enum.GameType.Creative, _enum.GameType.Spectator)
_maxDurability = {}
_insideUntil = [0.0]
_frozenTicks = [0.0]
_shared = {"state": (False, False, False, None, False, False, True, frozenset()), "next": 0.0, "busy": False}
CustomUIScreenProxy = clientApi.GetUIScreenProxyCls()


def register(_ctx):
    listenClientEvent("OnEntityInsideBlockClientEvent", _onInsideFreezing)


def _onInsideFreezing(args):
    if args.get("entityId") == LocalComps.localPlayer() and args.get("blockName") in HudOverlays.FREEZING_BLOCKS:
        _insideUntil[0] = time.time() + INSIDE_GRACE_SECONDS


def fullyFrozen():
    return _frozenTicks[0] >= HudOverlays.TICKS_TO_FREEZE


def forgetState():
    _shared["next"] = 0.0


def playerState(now):
    if now >= _shared["next"]:
        state = _shared["state"] = _playerState()
        active = _shared["busy"] or state[0] or state[3] is not None or state[5]
        _shared["next"] = now + (QUERY_SECONDS if active else IDLE_QUERY_SECONDS)
    return _shared["state"]


def _playerState():
    playerId = LocalComps.localPlayer()
    effects = frozenset(effect.get("effectName") for effect in LocalComps.playerComp("Effect").GetAllEffects() or ())
    gameType = LocalComps.levelComp("Game").GetPlayerGameType(playerId)
    blocked = gameType in _BLOCKED_MODES
    firstPerson = LocalComps.levelComp("PlayerView").GetPerspective() == FIRST_PERSON
    itemComp = LocalComps.playerComp("Item")
    armor = [itemComp.GetPlayerItem(_enum.ItemPosType.ARMOR, slot) or {} for slot in range(ARMOR_SLOTS)]
    texture = None
    helmet = armor[HEAD_SLOT]
    name = helmet.get("newItemName")
    if name in HudOverlays.HELMETS:
        if name not in _maxDurability:
            info = LocalComps.levelComp("Item").GetItemBasicInfo(name, 0) or {}
            _maxDurability[name] = int(info.get("maxDurability") or 0)
        texture = HudOverlays.helmetTexture(int(helmet.get("durability") or 0), _maxDurability[name])
    canFreeze = not any(piece.get("newItemName") in HudOverlays.FREEZE_IMMUNE_WEARABLES for piece in armor)
    return (HudOverlays.RADIATION_EFFECT in effects, blocked, firstPerson, texture, gameType == _enum.GameType.Spectator,
            _inPowderSnow(), canFreeze, effects)


def _inPowderSnow():
    foot = LocalComps.playerComp("Pos").GetFootPos()
    if not foot:
        return False
    blockInfo = LocalComps.levelComp("BlockInfo")
    for cell in HudOverlays.bodyCells(*foot):
        block = blockInfo.GetBlock(cell)
        if block and block[0] == HudOverlays.POWDER_SNOW:
            return True
    return False


class CreateNuclearHudOverlayProxy(CustomUIScreenProxy):
    def __init__(self, screenName, screenNode):
        super(CreateNuclearHudOverlayProxy, self).__init__(screenName, screenNode)
        self._screen = None
        self._parent = None
        self._panel = None
        self._nextCover = 0.0
        self._vision = None
        self._helmet = None
        self._frost = None
        self._alpha = 0.0
        self._frozen = 0.0
        self._heartFrozen = 0.0
        self._shownFrost = None
        self._last = None
        self._shownAlpha = None
        self._shownHelmet = False
        self._helmetTexture = None

    def OnCreate(self):
        node = self.GetScreenNode()
        self._screen = node.GetBaseUIControl(SCREEN_PATH)
        self._parent = node.GetBaseUIControl(PARENT_PATH)
        self._panel = node.GetBaseUIControl(PANEL_PATH)
        self._vision = node.GetBaseUIControl(VISION_PATH)
        self._helmet = node.GetBaseUIControl(HELMET_PATH)
        self._frost = node.GetBaseUIControl(FROST_PATH)
        forgetState()

    def OnDestroy(self):
        self._screen = self._parent = self._panel = self._vision = self._helmet = self._frost = None

    def OnTick(self):
        if self._vision is None or self._helmet is None or self._frost is None or not Presence.isReady("client"):
            return
        now = time.time()
        seconds = min(MAX_STEP_SECONDS, now - self._last) if self._last is not None else 0.0
        self._last = now
        irradiated, blocked, firstPerson, helmetTexture, spectator, inPowderSnow, canFreeze, _effects = playerState(now)
        self._alpha = HudOverlays.visionAlpha(self._alpha, irradiated, blocked, seconds)
        inNitrogen = now < _insideUntil[0]
        self._frozen = HudOverlays.frozenTicks(self._frozen, inNitrogen, spectator, seconds)
        if now >= self._nextCover and (self._alpha > 0.0 or self._frozen > 0.0 or helmetTexture is not None):
            self._nextCover = now + COVER_SECONDS
            self._coverScreen()
        self._showVision(self._alpha if firstPerson else 0.0)
        self._showHelmet(helmetTexture if firstPerson else None)
        self._heartFrozen = HudOverlays.heartFrozenTicks(self._heartFrozen, inNitrogen, inPowderSnow, canFreeze,
                                                         spectator, seconds)
        _frozenTicks[0] = self._heartFrozen
        self._showFrost(HudOverlays.frostAlpha(self._frozen))
        _shared["busy"] = self._alpha > 0.0 or self._frozen > 0.0 or self._heartFrozen > 0.0

    def _coverScreen(self):
        if self._screen is None or self._parent is None or self._panel is None:
            return
        size, parentSize = self._screen.GetSize(), self._parent.GetSize()
        if not all(value > 0.0 for value in tuple(size) + tuple(parentSize)):
            return
        pos = self._screen.GetGlobalPosition()
        if HudOverlays.sameRect(self._panel.GetGlobalPosition(), self._panel.GetSize(), pos, size):
            return
        offset = HudOverlays.centerOffset(pos, size, self._parent.GetGlobalPosition(), parentSize)
        for index, axis in enumerate(("x", "y")):
            self._panel.SetFullSize(axis, {"followType": "none", "absoluteValue": float(size[index])})
            self._panel.SetFullPosition(axis, {"followType": "none", "absoluteValue": offset[index]})

    def _showVision(self, alpha):
        alpha = round(alpha, 3)
        if alpha == self._shownAlpha:
            return
        self._shownAlpha = alpha
        self._vision.SetVisible(alpha > 0.0)
        if alpha > 0.0:
            self._vision.SetAlpha(alpha)

    def _showFrost(self, alpha):
        alpha = round(alpha, 3)
        if alpha == self._shownFrost:
            return
        self._shownFrost = alpha
        self._frost.SetVisible(alpha > 0.0)
        if alpha > 0.0:
            self._frost.SetAlpha(alpha)

    def _showHelmet(self, texture):
        if texture is not None and texture != self._helmetTexture:
            self._helmetTexture = texture
            self._helmet.asImage().SetSprite(texture)
        if (texture is not None) != self._shownHelmet:
            self._shownHelmet = texture is not None
            self._helmet.SetVisible(self._shownHelmet)


clientApi.GetNativeScreenManagerCls().instance().RegisterScreenProxy("hud.hud_screen", PROXY)
