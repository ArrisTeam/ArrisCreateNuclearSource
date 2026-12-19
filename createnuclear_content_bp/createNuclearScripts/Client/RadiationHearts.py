# -*- coding: utf-8 -*-

import math
import time

from ..CreateSDK import Presence
from ..QuModLibs.Client import clientApi
from ..Shared import RadiationHearts as Hearts
from . import HudOverlays as HudOverlaysClient
from . import LocalComps

ROOT_PATH = ("/variables_button_mappings_and_controls/safezone_screen_matrix/inner_matrix/safezone_screen_panel"
             "/root_screen_panel/root_panel")
LAYOUTS = ("centered_gui_elements_at_bottom_middle", "centered_gui_elements_at_bottom_middle_touch",
           "not_centered_gui_elements", "centered_ridingvr_gui_elements")
PANEL_NAME = "createnuclear_hearts"
LAYERS = ("bg", "mid", "top")
TEXTURE_DIR = "textures/createnuclear/gui/radiation_hearts/"
PROXY = "createNuclearScripts.Client.RadiationHearts.CreateNuclearRadiationHeartsProxy"
LAYOUT_SECONDS = 0.1

_enum = clientApi.GetMinecraftEnum()
CustomUIScreenProxy = clientApi.GetUIScreenProxyCls()


def _health():
    attr = LocalComps.playerComp("Attr")
    return (int(math.ceil(attr.GetAttrValue(_enum.AttrType.HEALTH) or 0)),
            float(attr.GetAttrMaxValue(_enum.AttrType.HEALTH) or 20),
            int(math.ceil(attr.GetAttrValue(_enum.AttrType.ABSORPTION) or 0)))


class _Panel(object):

    def __init__(self, node, layout, path):
        self.layout = node.GetBaseUIControl(layout)
        self.panel = node.GetBaseUIControl(path)
        self.slots = []
        self.shown = {}
        for index in range(Hearts.MAX_SLOTS):
            slot = node.GetBaseUIControl("%s/heart_%d" % (path, index))
            layers = [node.GetBaseUIControl("%s/heart_%d/%s" % (path, index, name)) for name in LAYERS]
            self.slots.append((slot, [layer.asImage() if layer else None for layer in layers]))

    def setVisible(self, visible):
        if self.panel:
            self.panel.SetVisible(visible)

    def isLayoutShown(self):
        return bool(self.layout and self.layout.GetVisible())

    def draw(self, wanted):
        for index, (slot, layers) in enumerate(self.slots):
            if slot is None:
                continue
            state, old = wanted.get(index), self.shown.get(index)
            if state == old:
                continue
            self.shown[index] = state
            if state is None or old is None:
                slot.SetVisible(state is not None)
            if state is None:
                continue
            x, y, sprites = state
            if old is None or old[0] != x or old[1] != y:
                slot.SetPosition((float(x), float(y)))
            if old is None or old[2] != sprites:
                _setSprites(layers, sprites)


def _setSprites(layers, sprites):
    for layer, image in enumerate(layers):
        if image is None:
            continue
        if layer < len(sprites):
            image.SetSprite(TEXTURE_DIR + sprites[layer])
        image.SetVisible(layer < len(sprites))


class CreateNuclearRadiationHeartsProxy(CustomUIScreenProxy):
    def __init__(self, screenName, screenNode):
        super(CreateNuclearRadiationHeartsProxy, self).__init__(screenName, screenNode)
        self._panels = []
        self._shownPanels = []
        self._nextLayout = 0.0
        self._active = False
        self._blink = Hearts.HealthBlink()
        self._drawnKey = None

    def OnCreate(self):
        node = self.GetScreenNode()
        for name in LAYOUTS:
            layout = "%s/%s" % (ROOT_PATH, name)
            path = "%s/%s/%s" % (layout, PANEL_NAME, Hearts.SLOTS_PANEL)
            if node.GetBaseUIControl(path):
                self._panels.append(_Panel(node, layout, path))
        HudOverlaysClient.forgetState()

    def OnDestroy(self):
        if self._active:
            clientApi.HideHealthGui(False)
        self._active = False
        self._panels = self._shownPanels = []

    def _lookAtLayouts(self, now):
        self._nextLayout = now + LAYOUT_SECONDS
        shown = [panel for panel in self._panels if panel.isLayoutShown()] or self._panels
        if shown != self._shownPanels:
            self._shownPanels = shown
            self._drawnKey = None

    def OnTick(self):
        if not self._panels or not Presence.isReady("client"):
            return
        now = time.time()
        state = HudOverlaysClient.playerState(now)
        irradiated, blocked, effects = state[0], state[1], state[-1]
        active = irradiated and not blocked
        if active != self._active:
            self._active = active
            self._drawnKey = None
            clientApi.HideHealthGui(active)
            for panel in self._panels:
                panel.setVisible(active)
        if not active:
            return
        health, maxHealth, absorption = _health()
        tick = int(now * 20)
        blinking = self._blink.update(tick, int(now * 1000), health)
        kind = Hearts.heartKind(effects, HudOverlaysClient.fullyFrozen())
        regen = Hearts.regenIndex(tick, maxHealth, "regeneration" in effects)
        shaking = health + absorption <= Hearts.LOW_HEALTH
        key = (health, maxHealth, absorption, self._blink.displayHealth, blinking, kind, regen, tick if shaking else None)
        if now >= self._nextLayout:
            self._lookAtLayouts(now)
        if key == self._drawnKey:
            return
        self._drawnKey = key
        hearts = Hearts.layout(health, maxHealth, absorption, self._blink.displayHealth, blinking, kind, regen, tick)
        wanted = dict((index, (x, y, tuple(sprites))) for index, x, y, sprites in hearts if index < Hearts.MAX_SLOTS)
        for panel in self._shownPanels:
            panel.draw(wanted)


clientApi.GetNativeScreenManagerCls().instance().RegisterScreenProxy("hud.hud_screen", PROXY)
