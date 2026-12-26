# -*- coding: utf-8 -*-

from ..CreateSDK.Base import Connect
from ..CreateSDK.Behaviours import WrenchableBehaviour, WrenchResult
from ..CreateSDK.Components import (NetworkComponent, ParticleEffectComponent, RPMComponent, ShaftConnectComponent,
                                    SixFacingComponent, StressProducerComponent)
from ..CreateSDK.Ecs import Component, Field, registerComponent

CONTROLLER_COMPONENT = "CreateNuclearReactorControllerComponent"
FLUID_INPUT_COMPONENT = "CreateNuclearReactorFluidInputComponent"
OUTPUT_COMPONENT = "CreateNuclearReactorOutputComponent"
ALARM_COMPONENT = "CreateNuclearReactorAlarmComponent"
OUTPUT_STRESS_PER_RPM = 64000


@registerComponent
class CreateNuclearReactorControllerComponent(Component):
    assembled = Field(default=False, persistent=True, synced=True)
    size = Field(default=0, persistent=True, synced=True)
    facing = Field(default="", persistent=True, synced=True)
    rodInputs = Field(default="", persistent=True)
    fluidInputs = Field(default="", persistent=True)
    outputs = Field(default="", persistent=True)
    alarms = Field(default="", persistent=True)
    registeredAt = Field(default="", persistent=True)
    pattern = Field(default="", persistent=True)
    blueprintData = Field(default="", persistent=True)
    heat = Field(default=0, persistent=True, synced=True)
    active = Field(default=False, persistent=True, synced=True)
    cycle = Field(default="", persistent=True)
    thermal = Field(default="", persistent=True)
    display = Field(default="", synced=True)
    owner = Field(default="", persistent=True)
    fluidLock = Field(default="", persistent=True)
    frameFluid = Field(default="", synced=True)
    frameFill = Field(default=0, synced=True)


@registerComponent
class CreateNuclearReactorFluidInputComponent(Component):

    SYNC_INTERVAL = 8

    fluid = Field(default="", persistent=True, synced=True)
    amount = Field(default=0, persistent=True, synced=True)
    capacity = Field(default=16000, persistent=True, synced=True)
    controller = Field(default="", persistent=True)


@registerComponent
class CreateNuclearReactorOutputComponent(Component):
    speed = Field(default=0, persistent=True)


@registerComponent
class CreateNuclearReactorAlarmComponent(Component):
    powered = Field(default=False, persistent=True)


OUTPUT_CONNECT = (
    Connect()
    .facing(1).addSimple(0, -1, 0, -1).done()
    .facing(0).addSimple(0, 1, 0).done()
    .facing(3).addSimple(0, 0, -1, -1).done()
    .facing(2).addSimple(0, 0, 1).done()
    .facing(5).addSimple(-1, 0, 0, -1).done()
    .facing(4).addSimple(1, 0, 0).done()
    .build()
)

class CreateNuclearControllerWrenchBehaviour(WrenchableBehaviour):

    def onWrenched(self, clickedFace, playerId, **kwargs):
        from ..QuModLibs.Server import levelId, serverApi
        from .Reactor import controllerWrenchable, wrenchedCardinal

        entity = self._entity
        comp = entity.getComponent(CONTROLLER_COMPONENT)
        if comp is None or not controllerWrenchable(comp.assembled, comp.pattern):
            return WrenchResult.HANDLED
        states = serverApi.GetEngineCompFactory().CreateBlockState(levelId).GetBlockStates(
            entity.blockPos, entity.dimensionId) or {}
        current = states.get("minecraft:cardinal_direction")
        turned = wrenchedCardinal(current, clickedFace)
        if current is None or turned == current:
            return WrenchResult.HANDLED
        entity._wrenchNewStates = {"minecraft:cardinal_direction": turned}
        return WrenchResult.PASS_THROUGH


class CreateNuclearAlarmWrenchBehaviour(WrenchableBehaviour):

    def onWrenched(self, clickedFace, playerId, **kwargs):
        return WrenchResult.HANDLED

    def onSneakWrenched(self, playerId, **kwargs):
        return WrenchResult.HANDLED


CONTROLLER_COMPONENTS = [(CreateNuclearReactorControllerComponent,)]
CONTROLLER_BEHAVIOURS = [(CreateNuclearControllerWrenchBehaviour,)]
ALARM_BEHAVIOURS = [(CreateNuclearAlarmWrenchBehaviour,)]
FLUID_INPUT_COMPONENTS = [(CreateNuclearReactorFluidInputComponent,)]
ALARM_COMPONENTS = [(CreateNuclearReactorAlarmComponent,)]
OUTPUT_COMPONENTS = [
    (SixFacingComponent,),
    (NetworkComponent,),
    (RPMComponent,),
    (ParticleEffectComponent, 0.75, 0.65),
    (StressProducerComponent, OUTPUT_STRESS_PER_RPM, 0),
    (ShaftConnectComponent, OUTPUT_CONNECT),
    (CreateNuclearReactorOutputComponent,),
]
OUTPUT_BEHAVIOURS = [(WrenchableBehaviour,)]


def encodePositions(positions):
    return ";".join("%d,%d,%d" % tuple(pos) for pos in positions)


_DECODE_CACHE_LIMIT = 256
_decoded = {}


def decodePositions(text):
    cached = _decoded.get(text)
    if cached is None:
        out = []
        for item in (text or "").split(";"):
            parts = item.split(",")
            if len(parts) == 3:
                try:
                    out.append(tuple(int(value) for value in parts))
                except ValueError:
                    continue
        if len(_decoded) >= _DECODE_CACHE_LIMIT:
            _decoded.clear()
        cached = _decoded[text] = tuple(out)
    return cached
