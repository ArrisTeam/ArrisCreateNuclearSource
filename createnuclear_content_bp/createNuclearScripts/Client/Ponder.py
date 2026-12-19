# -*- coding: utf-8 -*-

from ..CreateSDK.Log import diagnostic, log
from ..QuModLibs.Client import clientApi
from ..Shared import PonderDef


def _ponderApi():
    api = clientApi.ImportModule(PonderDef.PONDER_API_MODULE)
    if api is None or getattr(api, "API_VERSION", 0) < PonderDef.MIN_API_VERSION:
        return None
    return api


def register(_ctx):
    api = _ponderApi()
    if api is None:
        return
    from .PonderTimelines import TIMELINES
    failed = 0
    for name, args, kwargs in PonderDef.calls(TIMELINES):
        try:
            getattr(api, name)(*args, **kwargs)
        except Exception as error:
            failed += 1
            diagnostic("ponder: %s(%s) failed: %s" % (name, args[0], error))
    log("ponder: %d scenes, %d calls failed" % (len(PonderDef.SCENES), failed))
