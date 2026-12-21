# -*- coding: utf-8 -*-

from ..QuModLibs.Client import clientApi, levelId
from ..QuModLibs.Systems.Loader.Client import LoaderSystem
from ..Shared import Reactor
from ..Shared.ReactorComponents import CONTROLLER_COMPONENT

LIT_ENTITY = "create:lit_tank_fluid"
FALLBACK_ENTITY = "create:tank_fluid"
WIDTH = 14.0 / 16.0
RECHECK_TICKS = 20
SCALE_XZ = "query.mod.tank_scale_xz"
SCALE_Y = "query.mod.tank_scale_y"
_ext = [None]
_entityType = [FALLBACK_ENTITY]
_walls = {}
_tick = [0]


class _Run(object):

    def __init__(self, x, z, lowY, lowPart, highY, highPart):
        self.x, self.z = x, z
        self.lowY, self.lowPart, self.highY, self.highPart = lowY, lowPart, highY, highPart
        self.entityId = None
        self.fluid = None
        self.height = None


class _Wall(object):
    def __init__(self, signature, positions):
        self.signature = signature
        self.positions = positions
        self.runs = {}
        self.checked = None
        self.shown = None


def _frameParts(positions):
    blockInfo = clientApi.GetEngineCompFactory().CreateBlockInfo(levelId)
    names = {}

    def isFrame(pos):
        if pos not in names:
            block = blockInfo.GetBlock(pos)
            names[pos] = block[0] if block else ""
        return names[pos] == Reactor.FRAME

    return dict(((x, y, z), Reactor.framePart(isFrame((x, y + 1, z)), isFrame((x, y - 1, z))))
                for x, y, z in positions if isFrame((x, y, z)))


def _layout(wall):
    parts = _frameParts(wall.positions)
    runs = {}
    for x, z, lowY, highY in Reactor.frameRuns(list(parts)):
        key = (x, z, lowY, parts[(x, lowY, z)], highY, parts[(x, highY, z)])
        runs[key] = wall.runs.pop(key, None) or _Run(*key)
    for run in wall.runs.values():
        _destroy(run)
    wall.runs = runs


def _destroy(run):
    if run.entityId is not None:
        LoaderSystem.getSystem().DestroyClientEntity(run.entityId)
        run.entityId = None


def _drop(entityId):
    wall = _walls.pop(entityId, None)
    for run in wall.runs.values() if wall is not None else ():
        _destroy(run)


def _show(run, fluid, height):
    if run.entityId is None:
        if height <= 0:
            return True
        low = run.lowY + Reactor.FRAME_FLUID_BOUNDS[run.lowPart][0] / 16.0
        run.entityId = LoaderSystem.getSystem().CreateClientEntityByTypeStr(_entityType[0], (run.x + 0.5, low, run.z + 0.5),
                                                                            (0.0, 0.0))
        if not run.entityId:
            run.entityId = None
            return False
        run.fluid = run.height = None
        clientApi.GetEngineCompFactory().CreateQueryVariable(run.entityId).Set(SCALE_XZ, WIDTH)
    if fluid and run.fluid != fluid:
        if not (_ext[0].fluids.styleFluidColumn(run.entityId, fluid, 0) or {}).get("ok"):
            return False
        run.fluid = fluid
    if run.height != height:
        run.height = height
        clientApi.GetEngineCompFactory().CreateQueryVariable(run.entityId).Set(SCALE_Y, height)
    return True


def _refresh(entity, comp):
    size, facing = int(comp.size or 0), comp.facing
    fluid, fill = comp.frameFluid, int(comp.frameFill or 0) if comp.frameFluid else 0
    wall = _walls.get(entity.id)
    signature = (tuple(entity.blockPos), size, facing)
    if wall is not None and wall.signature != signature:
        _drop(entity.id)
        wall = None
    if wall is None:
        if not (size and facing and fill > 0):
            return
        wall = _walls[entity.id] = _Wall(signature, Reactor.framePositions(signature[0], size, facing))
    if wall.checked is None or _tick[0] - wall.checked >= RECHECK_TICKS:
        wall.checked = _tick[0]
        _layout(wall)
        wall.shown = None
    if wall.shown == (fluid, fill):
        return
    surface = Reactor.frameSurface(wall.positions, fill) if fill > 0 else None
    settled = True
    for run in wall.runs.values():
        height = Reactor.runLiquid(run.lowY, run.lowPart, run.highY, run.highPart, surface)[1] if surface is not None else 0.0
        settled = _show(run, fluid, height) and settled
    wall.shown = (fluid, fill) if settled else None


def register(ctx):
    from ..CreateSDK.Ecs import System, registerSystem

    _ext[0] = ctx.ext
    _entityType[0] = LIT_ENTITY if ctx.hasCapability("lit_fluid_column") else FALLBACK_ENTITY
    _walls.clear()

    @registerSystem("ClientWorld", priority=412)
    class CreateNuclearReactorFrameFluidSystem(System):
        requiredComponents = [CONTROLLER_COMPONENT]

        def update(self, dt=0):
            _tick[0] += 1
            for entity in list(self._matchedEntities):
                comp = entity.getComponent(CONTROLLER_COMPONENT)
                if comp is not None and entity.active:
                    _refresh(entity, comp)

        def onEntityRemoved(self, entity):
            _drop(entity.id)
            super(CreateNuclearReactorFrameFluidSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            _drop(entity.id)
            super(CreateNuclearReactorFrameFluidSystem, self).onEntitySilentRemoved(entity)
