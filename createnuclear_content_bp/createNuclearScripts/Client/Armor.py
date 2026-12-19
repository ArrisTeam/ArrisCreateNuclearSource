# -*- coding: utf-8 -*-

from ..CreateSDK.Log import diagnostic
from ..Shared.Armor import HELMETS


def register(ctx):
    for helmet in sorted(HELMETS):
        result = ctx.ext.goggles.registerWearable(helmet)
        if not (result or {}).get("ok"):
            diagnostic("goggle wearable %s not registered: %s" % (helmet, (result or {}).get("error")))
