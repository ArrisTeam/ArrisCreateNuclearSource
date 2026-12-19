# -*- coding: utf-8 -*-
from mod.common.mod import Mod

NAMESPACE = "createNuclearMain"
SYSTEM_NAME = "SettingsBridge"


@Mod.Binding(name="createNuclearMain", version="0.0.1")
class CreateNuclearMain(object):
    @Mod.InitClient()
    def initClient(self):
        import mod.client.extraClientApi as clientApi

        clientApi.RegisterSystem(NAMESPACE, SYSTEM_NAME, "createNuclearMainScripts.SettingsBridge.SettingsBridge")
