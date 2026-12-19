# -*- coding: utf-8 -*-
import mod.client.extraClientApi as clientApi

from . import ChangelogScreen

ClientSystem = clientApi.GetClientSystemCls()
compFactory = clientApi.GetEngineCompFactory()

VERSION = (1, 0, 75)
MOD_NAMESPACE = "createnuclear"
MOD_NAME = "机械动力：原子核动"
MOD_ICON = "textures/createnuclear/items/uranium_rod"
ABOUT_HEADER = "【模组信息】"
ABOUT_TEXT = "机械动力：原子核动 · 版本 v{version} · 棱花Arris"
SOURCE_TEXT = "移植自 Create Nuclear Team 的 Create Nuclear，按 GPL-3.0 授权"
BUTTON_CHANGELOG_NAME = "各版本新增、优化与修复的内容"
BUTTON_CHANGELOG_TEXT = "更新日志"
RETRY_TICKS = 60
FAST_TRIES = 30
SLOW_TICKS = 900
FALLBACK_TICKS = 90


def diagnostic(message):
    print("[createnuclear.settings] " + message)


def aboutText():
    return ABOUT_TEXT.format(version=".".join(str(part) for part in VERSION))


def _onChangelog(_control, _value):
    ChangelogScreen.openFromSettings()


def addHeader(inst, priority=0):
    inst.AddText(key="createnuclear_hdr_about", name=ABOUT_HEADER, priority=priority)
    inst.AddText(key="createnuclear_txt_about", name=aboutText(), priority=priority + 1)
    inst.AddText(key="createnuclear_txt_source", name=SOURCE_TEXT, priority=priority + 2)
    inst.AddButton(key="createnuclear_btn_changelog", name=BUTTON_CHANGELOG_NAME, buttonText=BUTTON_CHANGELOG_TEXT,
                   callback=_onChangelog, priority=priority + 3)
    return priority + 4


class SettingsBridge(ClientSystem):
    def __init__(self, namespace, systemName):
        ClientSystem.__init__(self, namespace, systemName)
        self.levelId = clientApi.GetLevelId()
        self.inst = None
        self.serial = 0
        self.tries = 0
        self.retryAt = 0
        self.ticks = 0
        self.uiReady = False
        self.ListenForEvent(clientApi.GetEngineNamespace(), clientApi.GetEngineSystemName(), "UiInitFinished", self,
                            self.onUiInit)

    def Destroy(self):
        self.UnListenForEvent(clientApi.GetEngineNamespace(), clientApi.GetEngineSystemName(), "UiInitFinished", self,
                              self.onUiInit)
        self.inst = None

    def addHeader(self, inst, priority=0):
        return addHeader(inst, priority)

    def onUiInit(self, _args=None):
        ChangelogScreen.register()
        self.uiReady = True
        self.inst = None
        self.tries = 0
        self.register()

    def register(self):
        if self.inst is not None:
            return self.inst
        self.tries += 1
        self.retryAt = self.ticks + (RETRY_TICKS if self.tries < FAST_TRIES else SLOW_TICKS)
        window = compFactory.CreateNeteaseWindow(self.levelId)
        inst = window.RegisterSettingInst(MOD_NAMESPACE, MOD_NAME, MOD_ICON) if window is not None else None
        if inst is None:
            if self.tries == FAST_TRIES:
                diagnostic("RegisterSettingInst 连续 %d 次返回 None，之后每 30 秒再试" % self.tries)
            return None
        inst.Clear()
        addHeader(inst)
        self.inst = inst
        self.serial += 1
        return inst

    def Update(self):
        self.ticks += 1
        if self.inst is None and self.ticks >= self.retryAt and (self.uiReady or self.ticks >= FALLBACK_TICKS):
            self.register()
