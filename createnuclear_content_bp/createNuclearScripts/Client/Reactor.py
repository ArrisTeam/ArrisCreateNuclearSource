# -*- coding: utf-8 -*-

import math
import time

from ..CreateSDK.Ecs import System, registerSystem
from ..QuModLibs.Client import clientApi, levelId
from . import Lang, LocalComps
from .EventListen import listenClientEvent
from ..Shared import ReactorDisplay, ReactorHeat, ReactorInputs, SoundRange
from ..Shared.Fluids import FLUIDS, langKey
from ..Shared.Reactor import ALARM, CONTROLLER, FLUID_INPUT, OUTPUT
from ..Shared.ReactorComponents import (ALARM_BEHAVIOURS, ALARM_COMPONENT, ALARM_COMPONENTS, CONTROLLER_BEHAVIOURS,
                                        CONTROLLER_COMPONENT, CONTROLLER_COMPONENTS, FLUID_INPUT_COMPONENT,
                                        FLUID_INPUT_COMPONENTS, OUTPUT_BEHAVIOURS, OUTPUT_COMPONENTS)

MIN_PLAY_SECONDS = 0.5
RUNNING_REACH, ALARM_REACH = 16.0, 160.0
GOGGLE_ROWS = 8
PERCENT = "%%"
EMPTY_TANK = "空"
FLUID_IDS = frozenset(fluid for fluid, _flowing, _bucket, _texture in FLUIDS)
_rowSegments = [False]


class _LoopingSounds(object):
    def __init__(self, sound, reach):
        self.sound = sound
        self.reach = reach
        self.playing = {}
        self.stopping = {}

    def _stop(self, key):
        current = self.playing.pop(key)
        self.stopping[current[0]] = current[1]

    def set(self, key, blockPos, wanted, now, listener=None):
        current = self.playing.get(key)
        if not wanted or not blockPos:
            if current is not None:
                self._stop(key)
            return
        if (current is not None and current[2] == SoundRange.POSITIONAL) or not listener or not listener[1]:
            return
        center = (blockPos[0] + 0.5, blockPos[1] + 0.5, blockPos[2] + 0.5)
        distance = math.sqrt(sum((a - b) ** 2 for a, b in zip(listener[1], center)))
        band = SoundRange.bandOf(distance, self.reach, current[2] if current is not None else None)
        if current is not None:
            if band == current[2] or now - current[1] < MIN_PLAY_SECONDS:
                return
            self._stop(key)
        if band is None:
            return
        audio = clientApi.GetEngineCompFactory().CreateCustomAudio(levelId)
        if band == SoundRange.POSITIONAL:
            musicId = audio.PlayCustomMusic(self.sound, center, 1.0, 1.0, True, None)
        else:
            musicId = audio.PlayCustomMusic(self.sound, (0.0, 0.0, 0.0), SoundRange.volumeOf(band), 1.0, True, listener[0])
        if SoundRange.started(musicId):
            self.playing[key] = (musicId, now, band)

    def flush(self, now):
        audio = None
        for musicId, started in list(self.stopping.items()):
            if now - started >= MIN_PLAY_SECONDS:
                audio = audio or clientApi.GetEngineCompFactory().CreateCustomAudio(levelId)
                audio.StopCustomMusicById(musicId, 0.0)
                del self.stopping[musicId]


def controllerGoggles(ctx):
    entity = ctx.get("entity")
    comp = entity.getComponent(CONTROLLER_COMPONENT) if ctx.get("wearingGoggles") and entity is not None else None
    if comp is None or not comp.display:
        return None
    items, fluids, capacity = ReactorDisplay.decode(comp.display)
    heat = int(comp.heat or 0)
    level = ReactorHeat.heatLevel(heat, int(comp.size or 5))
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


_sounds = _LoopingSounds("createnuclear.reactor_running", RUNNING_REACH)
_alarmSounds = _LoopingSounds("createnuclear.reactor_alarm", ALARM_REACH)


def _listener():
    return LocalComps.localPlayer(), LocalComps.playerComp("Pos").GetPos()


def _loopSystem(componentName, sounds, flag, priority):
    @registerSystem("ClientWorld", priority=priority)
    class CreateNuclearReactorLoopSoundSystem(System):
        requiredComponents = [componentName]

        def update(self, dt=0):
            now = time.time()
            listener = _listener() if self._matchedEntities else None
            for entity in list(self._matchedEntities):
                comp = entity.getComponent(componentName)
                sounds.set(entity.id, entity.blockPos, bool(entity.active and comp is not None and getattr(comp, flag)),
                           now, listener)
            sounds.flush(now)

        def onEntityRemoved(self, entity):
            sounds.set(entity.id, None, False, time.time())
            super(CreateNuclearReactorLoopSoundSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            sounds.set(entity.id, None, False, time.time())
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


def register(ctx):
    ctx.ext.registerBlock(CONTROLLER, components=CONTROLLER_COMPONENTS, behaviours=CONTROLLER_BEHAVIOURS)
    ctx.ext.registerBlock(FLUID_INPUT, components=FLUID_INPUT_COMPONENTS)
    ctx.ext.registerBlock(OUTPUT, components=OUTPUT_COMPONENTS, behaviours=OUTPUT_BEHAVIOURS)
    _registerOutputPose()
    ctx.ext.registerBlock(ALARM, components=ALARM_COMPONENTS, behaviours=ALARM_BEHAVIOURS)
    if ctx.hasCapability("empty_hand_passthrough"):
        ctx.ext.registerEmptyHandPassthrough(CONTROLLER)
    _loopSystem(CONTROLLER_COMPONENT, _sounds, "active", 410)
    _loopSystem(ALARM_COMPONENT, _alarmSounds, "powered", 411)
    listenClientEvent("PlayerTryPutCustomContainerItemClientEvent", _onTryPutRod)
    listenClientEvent("PlayerTryAddCustomContainerItemClientEvent", _onTryAddRod)
    _rowSegments[0] = ctx.hasCapability("goggle_row_segments")
    if ctx.hasCapability("goggle_info_providers"):
        ctx.ext.goggles.registerProvider(CONTROLLER, controllerGoggles)
        ctx.ext.goggles.registerProvider(FLUID_INPUT, fluidInputGoggles)
