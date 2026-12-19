# -*- coding: utf-8 -*-

import random

from ..CreateSDK.WorldFx import playWorldSound
from ..QuModLibs.Server import System as GameSystem, levelId, serverApi
from ..Shared import Dispensers, Potions
from . import DispenseBehaviors
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_MOB = serverApi.GetMinecraftEnum().EntityType.Mob
CLOUD_PARTICLE_PERIOD = 10
CLOUD_REACH_BELOW = 3.0
DIMENSION_NAMES = {0: "overworld", 1: "nether", 2: "the_end"}
LAUNCH_SOUND = "random.bow"
LAUNCH_PITCH = 1.2
_clouds = []
_random = random.Random()


def register(_ctx):
    listenServerEvent("ProjectileDoHitEffectEvent", _onPotionHit)
    listenServerEvent("OnSimTickServerEvent", _onCloudTick)
    DispenseBehaviors.register(Potions.THROWN_ITEMS, _dispenseThrown)


def _effectShort(name):
    return Potions.POTIONS[name][0].split(":", 1)[1]


def _particle(identifier, pos, dimensionId):
    if dimensionId not in DIMENSION_NAMES:
        return
    compFactory.CreateCommand(levelId).SetCommand("/execute in %s run particle %s %.3f %.3f %.3f" % (
        DIMENSION_NAMES[dimensionId], identifier, pos[0], pos[1], pos[2]))


def _dispenseThrown(pos, dimensionId, _slot, item, facing, dropped):
    kind, name = Potions.THROWN_ITEMS[item]
    position = Dispensers.launchPosition(pos, facing)
    direction, power = Dispensers.projectileParam(
        Dispensers.launchVelocity(facing, Potions.DISPENSE_POWER, Potions.DISPENSE_INACCURACY, _random))
    projectileId = compFactory.CreateProjectile(levelId).CreateProjectileEntity(
        dropped, Potions.itemName(Potions.projectileName(kind, name)),
        {"position": position, "direction": direction, "power": power})
    if not projectileId or projectileId == "-1":
        return
    GameSystem.DestroyEntity(dropped)
    playWorldSound(LAUNCH_SOUND, position, dimensionId, 1.0, LAUNCH_PITCH)


def _mobsIn(low, high, dimensionId):
    for entityId in compFactory.CreateGame(levelId).GetEntitiesInSquareArea(None, low, high, dimensionId) or ():
        if (compFactory.CreateEngineType(entityId).GetEngineType() or 0) & _MOB:
            yield entityId


def _footPos(entityId):
    return compFactory.CreatePos(entityId).GetFootPos()


def _give(entityId, name, ticks):
    effect, _ticks, amplifier = Potions.POTIONS[name]
    compFactory.CreateEffect(entityId).AddEffectToEntity(effect, ticks / 20.0, amplifier, True)


def _onPotionHit(args):
    projectileId = args.get("id")
    identifier = compFactory.CreateEngineType(projectileId).GetEngineTypeStr() if projectileId else None
    thrown = Potions.PROJECTILES.get(identifier)
    if thrown is None:
        return
    kind, name = thrown
    dimensionId = compFactory.CreateDimension(projectileId).GetEntityDimensionId()
    pos = (float(args.get("x", 0.0)), float(args.get("y", 0.0)), float(args.get("z", 0.0)))
    _particle("%s:potion_splash_%s" % (Potions.NAMESPACE, _effectShort(name)), pos, dimensionId)
    if kind == Potions.SPLASH:
        direct = args.get("targetId") if args.get("hitTargetType") == "ENTITY" else None
        _splash(pos, dimensionId, name, direct)
    else:
        _clouds.append([Potions.EffectCloud(), dimensionId, pos, name])


def _splash(pos, dimensionId, name, direct):
    ticks = Potions.POTIONS[name][1]
    reach, height = Potions.SPLASH_RANGE, Potions.SPLASH_HEIGHT
    low = (pos[0] - reach, pos[1] - height, pos[2] - reach)
    high = (pos[0] + reach, pos[1] + height, pos[2] + reach)
    for entityId in _mobsIn(low, high, dimensionId):
        foot = _footPos(entityId)
        if foot is None:
            continue
        distanceSq = sum((a - b) ** 2 for a, b in zip(foot, pos))
        given = Potions.splashTicks(ticks, distanceSq, entityId == direct)
        if given > Potions.MIN_EFFECT_TICKS:
            _give(entityId, name, given)


def _onCloudTick(_args=None):
    if not _clouds:
        return
    for entry in list(_clouds):
        cloud, dimensionId, pos, name = entry
        if not cloud.advance() or not _settle(cloud, dimensionId, pos, name):
            _clouds.remove(entry)
            continue
        if cloud.age % CLOUD_PARTICLE_PERIOD == 0:
            tag = ("%.1f" % Potions.cloudBucket(cloud.radius)).replace(".", "_")
            _particle("%s:effect_cloud_%s_%s" % (Potions.NAMESPACE, _effectShort(name), tag),
                      (pos[0], pos[1] + 0.1, pos[2]), dimensionId)


def _touchesCloud(entityId, foot, pos):
    height = (compFactory.CreateCollisionBox(entityId).GetSize() or (0.6, 1.8))[1]
    return foot[1] <= pos[1] + Potions.LINGERING_HEIGHT and foot[1] + height >= pos[1]


def _settle(cloud, dimensionId, pos, name):
    if not cloud.settling():
        return True
    radius = cloud.radius
    low = (pos[0] - radius, pos[1] - CLOUD_REACH_BELOW, pos[2] - radius)
    high = (pos[0] + radius, pos[1] + Potions.LINGERING_HEIGHT, pos[2] + radius)
    ticks = Potions.thrownTicks(Potions.LINGERING, Potions.POTIONS[name][1])
    mobs = list(_mobsIn(low, high, dimensionId))
    _random.shuffle(mobs)
    for entityId in mobs:
        foot = _footPos(entityId)
        if foot is None or not _touchesCloud(entityId, foot, pos):
            continue
        if cloud.reach(entityId, (foot[0] - pos[0]) ** 2 + (foot[2] - pos[2]) ** 2):
            _give(entityId, name, ticks)
            if not cloud.alive():
                return False
    return True
