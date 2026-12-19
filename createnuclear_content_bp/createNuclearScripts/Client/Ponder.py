# -*- coding: utf-8 -*-

from ..CreateSDK.Log import diagnostic, log
from ..QuModLibs.Client import clientApi, levelId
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
    timelines = TIMELINES
    if api.API_VERSION < PonderDef.GEOMETRY_API_VERSION:
        timelines = dict((scene, dict(timeline, render=GeometryWithMaterials(PonderDef.entityId(scene), timeline["render"])))
                         for scene, timeline in TIMELINES.items())
    failed = 0
    for name, args, kwargs in PonderDef.calls(timelines):
        try:
            getattr(api, name)(*args, **kwargs)
        except Exception as error:
            failed += 1
            diagnostic("ponder: %s(%s) failed: %s" % (name, args[0], error))
    log("ponder: %d scenes, %d calls failed" % (len(PonderDef.SCENES), failed))


class GeometryWithMaterials(dict):

    def __init__(self, identifier, render):
        dict.__init__(self, render)
        self._identifier = identifier

    def get(self, key, default=None):
        if key == "materials":
            actorRender = clientApi.GetEngineCompFactory().CreateActorRender(levelId)
            for slot, geometry in sorted(self["geometry"].items()):
                actorRender.AddActorGeometry(self._identifier, slot, geometry)
        return dict.get(self, key, default)
