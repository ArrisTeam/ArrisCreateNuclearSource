# -*- coding: utf-8 -*-
import mod.client.extraClientApi as clientApi

ScreenNode = clientApi.GetScreenNodeCls()
ViewBinder = clientApi.GetViewBinderCls()
compFactory = clientApi.GetEngineCompFactory()

NAMESPACE = "createNuclearMain"
UI_KEY = "changelog"
SCREEN_DEF = "createnuclear_changelog.changelog_screen"
CLASS_PATH = "createNuclearMainScripts.ChangelogScreen.ChangelogScreen"
OPEN_DELAY = 0.05


class ChangelogScreen(ScreenNode):
    def __init__(self, namespace, name, param):
        ScreenNode.__init__(self, namespace, name, param)

    @ViewBinder.binding(ViewBinder.BF_ButtonClickUp, "#createnuclear_changelog_close")
    def onCloseClicked(self, _args):
        clientApi.PopScreen()


def register():
    clientApi.RegisterUI(NAMESPACE, UI_KEY, CLASS_PATH, SCREEN_DEF)


def openScreen():
    if clientApi.GetUI(NAMESPACE, UI_KEY) is None:
        clientApi.PushScreen(NAMESPACE, UI_KEY)


def openFromSettings():
    levelId = clientApi.GetLevelId()
    compFactory.CreateNeteaseWindow(levelId).CloseSettingUI()
    compFactory.CreateGame(levelId).AddTimer(OPEN_DELAY, openScreen)
