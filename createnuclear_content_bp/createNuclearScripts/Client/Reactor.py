# -*- coding: utf-8 -*-

import time

from ..CreateSDK.ClientInteractions import registerBlockUseInterceptor, syncNow
from ..CreateSDK.Ecs import System, registerSystem
from ..QuModLibs.Client import clientApi
from . import Lang
from .EventListen import listenClientEvent
from .LoopingSounds import LoopingSounds, listener
from ..Shared import ReactorDisplay, ReactorHeat, ReactorInputs, SoundRange
from ..Shared.Fluids import FLUIDS, langKey
from ..Shared.Reactor import ALARM, CONTROLLER, FLUID_INPUT, OUTPUT
from ..Shared.ReactorComponents import (ALARM_BEHAVIOURS, ALARM_COMPONENTS, CONTROLLER_BEHAVIOURS, CONTROLLER_COMPONENT,
                                        CONTROLLER_COMPONENTS, FLUID_INPUT_COMPONENT, FLUID_INPUT_COMPONENTS, OUTPUT_BEHAVIOURS,
                                        OUTPUT_COMPONENTS)

GOGGLE_ROWS = 8
PERCENT = "%%"
EMPTY_TANK = "空"
FLUID_IDS = frozenset(fluid for fluid, _flowing, _bucket, _texture in FLUIDS)
_rowSegments = [False]


def controllerGoggles(ctx):
    entity = ctx.get("entity")
    comp = entity.getComponent(CONTROLLER_COMPONENT) if ctx.get("wearingGoggles") and entity is not None else None
    if comp is None:
        return None
    return controllerRows(comp.display, comp.heat, comp.size)


def controllerRows(display, heat, size):
    """Format either an ECS component or an authoritative moving-body sample."""
    items, fluids, capacity = ReactorDisplay.decode(display)
    heat = int(heat or 0)
    level = ReactorHeat.heatLevel(heat, int(size or 5))
    rows = [{"label": "", "value": Lang.text(key), "color": "gray"}
            for key in ("createnuclear.gui.gauge.info_header", "createnuclear.gui.reactor_controller.info_header.title")]
    rows.append({"label": "", "value": " %s %s (%s %s)" % (
        ReactorDisplay.progressBar(ReactorDisplay.heatBars(level)), Lang.text("createnuclear.tooltip.heatLevel." + level),
        "{:,}".format(abs(heat)), Lang.text("createnuclear.generic.unit.heat")), "color": ReactorDisplay.LEVEL_COLORS[level]})
    for name, count in items:
        rows.append(_segmentRow(((Lang.itemName(name) + ": ", "gray"), ("{:,}".format(count), "gold")), "gold"))
    if not items:
        rows.append(_segmentRow(((Lang.text("createnuclear.tooltip.item.empty.rod").strip(), "gray"), ("0", "gold")), "gold"))
    for fluid, amount in fluids:
        name = Lang.text("createnuclear.tooltip.fluid").replace("%s", Lang.text(ReactorDisplay.fluidLangKey(fluid)))
        rows.append({"label": "", "value": name.strip(), "color": "gray"})
        rows.append(_fillRow(ReactorDisplay.fillBars(amount, capacity), ReactorDisplay.fillPercent(amount, capacity)))
    if not fluids:
        rows.append({"label": "", "value": Lang.text("createnuclear.tooltip.fluid.none").strip(), "color": "gray"})
        rows.append(_fillRow(0, 0))
    return {"rows": rows[:GOGGLE_ROWS]}


def fluidInputGoggles(ctx):
    entity = ctx.get("entity")
    comp = entity.getComponent(FLUID_INPUT_COMPONENT) if ctx.get("wearingGoggles") and entity is not None else None
    if comp is None:
        return None
    amount = int(comp.amount or 0)
    name = fluidName(comp.fluid) if comp.fluid and amount > 0 else EMPTY_TANK
    return {"fluidContainer": [{"name": name, "current": max(amount, 0), "max": int(comp.capacity or 0)}]}


def fluidName(fluid):
    return Lang.text(langKey(fluid) if fluid in FLUID_IDS else ReactorDisplay.fluidLangKey(fluid))


def _segmentRow(segments, color):
    return {"segments": [{"text": text, "color": part} for text, part in segments],
            "label": "", "value": "".join(text for text, _ in segments), "color": color}


def _fillRow(bars, percent):
    return {"label": "", "value": " %s  %d%s" % (ReactorDisplay.progressBar(bars), percent, PERCENT),
            "color": "blue" if _rowSegments[0] else "aqua"}


_running = LoopingSounds("createnuclear.reactor_running", SoundRange.RUNNING_REACH)


def _registerRunningSound():
    @registerSystem("ClientWorld", priority=410)
    class CreateNuclearReactorLoopSoundSystem(System):
        requiredComponents = [CONTROLLER_COMPONENT]

        def update(self, dt=0):
            now = time.time()
            heardBy = listener() if self._matchedEntities else None
            for entity in list(self._matchedEntities):
                comp = entity.getComponent(CONTROLLER_COMPONENT)
                wanted = comp is not None and comp.active and entity.active and entity.dimensionId == heardBy[2]
                _running.set(entity.id, entity.blockPos, bool(wanted), now, heardBy)
            _running.flush(now)

        def onEntityRemoved(self, entity):
            _running.set(entity.id, None, False, time.time())
            super(CreateNuclearReactorLoopSoundSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            _running.set(entity.id, None, False, time.time())
            super(CreateNuclearReactorLoopSoundSystem, self).onEntitySilentRemoved(entity)

    return CreateNuclearReactorLoopSoundSystem


def _onTryPutRod(args):
    if args.get("collectionName") == ReactorInputs.ROD_CONTAINER             and not ReactorInputs.isRod((args.get("itemDict") or {}).get("newItemName")):
        args["cancel"] = True


def _onTryAddRod(args):
    _onTryPutRod(args)


def _registerOutputPose():
    from ..CreateSDK.ClientPlacements import CreativeMotorPlacement

    class CreateNuclearReactorOutputPose(CreativeMotorPlacement):
        BLOCK_ID = OUTPUT

    return CreateNuclearReactorOutputPose


def _claimsBucket(args):
    if args.get("blockName") != FLUID_INPUT:
        return False
    held = clientApi.GetEngineCompFactory().CreateItem(clientApi.GetLocalPlayerId()).GetCarriedItem() or {}
    return held.get("count", 0) > 0 and ReactorInputs.isBucket(held.get("newItemName")) and not syncNow()


def register(ctx):
    ctx.ext.registerBlock(CONTROLLER, components=CONTROLLER_COMPONENTS, behaviours=CONTROLLER_BEHAVIOURS)
    ctx.ext.registerBlock(FLUID_INPUT, components=FLUID_INPUT_COMPONENTS)
    ctx.ext.registerBlock(OUTPUT, components=OUTPUT_COMPONENTS, behaviours=OUTPUT_BEHAVIOURS)
    _registerOutputPose()
    ctx.ext.registerBlock(ALARM, components=ALARM_COMPONENTS, behaviours=ALARM_BEHAVIOURS)
    if ctx.hasCapability("empty_hand_passthrough"):
        ctx.ext.registerEmptyHandPassthrough(CONTROLLER)
    _registerRunningSound()
    registerBlockUseInterceptor(_claimsBucket)
    listenClientEvent("PlayerTryPutCustomContainerItemClientEvent", _onTryPutRod)
    listenClientEvent("PlayerTryAddCustomContainerItemClientEvent", _onTryAddRod)
    _rowSegments[0] = ctx.hasCapability("goggle_row_segments")
    if ctx.hasCapability("goggle_info_providers"):
        ctx.ext.goggles.registerProvider(CONTROLLER, controllerGoggles)
        ctx.ext.goggles.registerProvider(FLUID_INPUT, fluidInputGoggles)
