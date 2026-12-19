# -*- coding: utf-8 -*-

import math
import time

from ..QuModLibs.Client import AllowCall, clientApi, levelId
from ..QuModLibs.Systems.Loader.Client import LoaderSystem
from ..Shared import NuclearExplosion as Rules
from ..Shared import Settings
from . import SettingsPage
from .EventListen import listenClientEvent

ENTITY = "createnuclear:nuclear_mushroom_cloud"
EMITTERS = ("createnuclear:nuclear_mushroom_cloud_smoke", "createnuclear:nuclear_mushroom_cloud_explosion")
RINGING = "createnuclear.explosion.ringing"
MAIN = "createnuclear.explosion.main"
RUMBLE = "createnuclear.explosion.rumble"
MAX_SIZE = 10.0
TICK_SECONDS = 0.05
CHILD_PARTICLE_RANGE = 32.0
DARK_BRIGHTNESS = 0.37
DARK_TINT, DARK_TINT_COLOR = 0.15, (255, 140, 140)
OFFSET_QUERIES = ("query.mod.nuke_dx", "query.mod.nuke_dy", "query.mod.nuke_dz")
_clouds = []
_dark = {"enabled": False, "level": 0.0}


def _baseOf(origin):
    return origin[0], origin[1] - 0.5, origin[2]


class _Cloud(object):
    def __init__(self, entityId, origin, size, started):
        self.entityId = entityId
        self.origin = origin
        self.base = _baseOf(origin)
        self.following = True
        self.offset = None
        self.posComp = None
        self.queryComp = None
        self.size = size
        self.lifetime = Rules.cloudLifetime(size)
        self.started = started
        self.emitters = []
        self.hidden = False
        self.sounds = {}
        self.fired = set()

    def ticks(self, now):
        return int((now - self.started) / TICK_SECONDS)

    def finished(self, ticks):
        return ticks > self.lifetime + Rules.DARK_LINGER_TICKS + int(1.0 / Rules.DARK_DECAY) and \
            ticks > Rules.SOUND_START_TICK + self.lifetime + Rules.RUMBLE_FADE_TICKS


def register(_ctx):
    listenClientEvent("OnScriptTickClient", _tick)
    listenClientEvent("GameRenderTickEvent", _onRenderTick)


def _flashEnabled():
    return SettingsPage.localEnabled(Settings.NUKE_FLASH)


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and not math.isinf(value) and value == value


def _audio():
    return clientApi.GetEngineCompFactory().CreateCustomAudio(levelId)


@AllowCall
def CreateNuclearNukeCloud(x, y, z, size):
    if not all(_number(value) for value in (x, y, z, size)) or not 0 < size <= MAX_SIZE:
        return
    origin = (float(x), float(y), float(z))
    camera = _cameraPos()
    entityId = LoaderSystem.getSystem().CreateClientEntityByTypeStr(ENTITY, camera or _baseOf(origin), (0.0, 0.0))
    if not entityId:
        return
    compFactory = clientApi.GetEngineCompFactory()
    compFactory.CreateModel(entityId).SetEntityShadowShow(False)
    cloud = _Cloud(entityId, origin, size, time.time())
    cloud.posComp = compFactory.CreatePos(entityId)
    cloud.queryComp = query = compFactory.CreateQueryVariable(entityId)
    values = (("query.mod.nuke_scale", Rules.cloudScale(size)), ("query.mod.nuke_lifetime", float(cloud.lifetime)))
    for name, value in values + tuple((name, 0.0) for name in OFFSET_QUERIES):
        query.Register(name, 0.0)
        query.Set(name, value)
    if camera:
        _follow(cloud, camera)
    if _flashEnabled():
        _playRinging(cloud)
    _clouds.append(cloud)


def _cameraPos():
    position = clientApi.GetEngineCompFactory().CreateCamera(levelId).GetPosition()
    return tuple(float(value) for value in position) if position else None


def _follow(cloud, camera):
    cloud.posComp.SetPosForClientEntity(camera)
    offset = (cloud.base[0] - camera[0], cloud.base[1] - camera[1], cloud.base[2] - camera[2])
    if offset != cloud.offset:
        cloud.offset = offset
        for name, value in zip(OFFSET_QUERIES, offset):
            cloud.queryComp.Set(name, value)


def _onRenderTick(_args=None):
    if not _clouds:
        return
    camera = None
    for cloud in _clouds:
        if cloud.following:
            camera = camera or _cameraPos()
            if not camera:
                return
            _follow(cloud, camera)


def _distance(a, b):
    return math.sqrt(sum((p - q) ** 2 for p, q in zip(a, b)))


def _playRinging(cloud):
    playerId = clientApi.GetLocalPlayerId()
    playerPos = clientApi.GetEngineCompFactory().CreatePos(playerId).GetPos()
    volume = 1.0 - _distance(playerPos, cloud.origin) / Rules.RINGING_RANGE if playerPos else 0.0
    if volume > 0:
        cloud.sounds[RINGING] = _audio().PlayCustomMusic(RINGING, (0.0, 0.0, 0.0), volume, 1.0, False, playerId)


def _startEmitters(cloud):
    particles = clientApi.GetEngineCompFactory().CreateParticleSystem(None)
    for name in EMITTERS:
        emitterId = particles.Create(name, cloud.origin, (0.0, 0.0, 0.0))
        if emitterId is None:
            continue
        particles.SetVariable(emitterId, "variable.scale", Rules.cloudScale(cloud.size))
        particles.SetVariable(emitterId, "variable.cloud_lifetime", float(cloud.lifetime))
        cloud.emitters.append(emitterId)


def _stopEmitters(cloud):
    particles = clientApi.GetEngineCompFactory().CreateParticleSystem(None)
    for emitterId in cloud.emitters:
        particles.Remove(emitterId)
    cloud.emitters = []


def _toggleEmitters(cloud, playerPos):
    if not cloud.emitters or not playerPos:
        return
    hide = _distance(playerPos, cloud.origin) > CHILD_PARTICLE_RANGE
    if hide != cloud.hidden:
        cloud.hidden = hide
        particles = clientApi.GetEngineCompFactory().CreateParticleSystem(None)
        for emitterId in cloud.emitters:
            (particles.Hide if hide else particles.Show)(emitterId)


def _once(cloud, key, ready):
    if ready and key not in cloud.fired:
        cloud.fired.add(key)
        return True
    return False


def _stopSound(cloud, name, fadeSeconds):
    musicId = cloud.sounds.pop(name, None)
    if musicId:
        _audio().StopCustomMusicById(musicId, fadeSeconds)


def _advance(cloud, ticks, playerId):
    lifetime = cloud.lifetime
    if _once(cloud, "emitters", Rules.BALL_TICKS <= ticks < lifetime - Rules.CLOUD_FADE_TICKS):
        _startEmitters(cloud)
    if _once(cloud, "sounds", ticks >= Rules.SOUND_START_TICK):
        cloud.sounds[MAIN] = _audio().PlayCustomMusic(MAIN, (0.0, 0.0, 0.0), 1.0, 1.0, False, playerId)
        cloud.sounds[RUMBLE] = _audio().PlayCustomMusic(RUMBLE, (0.0, 0.0, 0.0), 1.0, 1.0, True, playerId)
    if _once(cloud, "ringing_fade", ticks >= Rules.RINGING_FADES_AT):
        _stopSound(cloud, RINGING, (Rules.RINGING_TICKS - Rules.RINGING_FADES_AT) * TICK_SECONDS)
    if _once(cloud, "main_cut", ticks >= Rules.SOUND_START_TICK + Rules.mainSoundTicks(lifetime)):
        _stopSound(cloud, MAIN, 0.0)
    if _once(cloud, "emitters_end", ticks >= lifetime - Rules.CLOUD_FADE_TICKS):
        _stopEmitters(cloud)
    if _once(cloud, "entity", ticks >= lifetime):
        cloud.following = False
        LoaderSystem.getSystem().DestroyClientEntity(cloud.entityId)
    if _once(cloud, "rumble_fade", ticks >= Rules.SOUND_START_TICK + lifetime):
        _stopSound(cloud, RUMBLE, Rules.RUMBLE_FADE_TICKS * TICK_SECONDS)


def _applyDarkness(level):
    if abs(level - _dark["level"]) < 0.005 and (level > 0) == _dark["enabled"]:
        return
    _dark["level"] = level
    post = clientApi.GetEngineCompFactory().CreatePostProcess(levelId)
    if level > 0:
        if not _dark["enabled"]:
            _dark["enabled"] = True
            post.SetEnableColorAdjustment(True)
        post.SetColorAdjustmentBrightness(1.0 - DARK_BRIGHTNESS * level)
        post.SetColorAdjustmentTint(DARK_TINT * level, DARK_TINT_COLOR)
    elif _dark["enabled"]:
        _dark["enabled"] = False
        post.SetColorAdjustmentBrightness(1.0)
        post.SetColorAdjustmentTint(0.0, DARK_TINT_COLOR)
        post.SetEnableColorAdjustment(False)


def _tick(_args=None):
    if not _clouds and not _dark["enabled"]:
        return
    now = time.time()
    playerId = clientApi.GetLocalPlayerId()
    playerPos = clientApi.GetEngineCompFactory().CreatePos(playerId).GetPos()
    level = 0.0
    flash = _flashEnabled()
    for cloud in list(_clouds):
        ticks = cloud.ticks(now)
        _advance(cloud, ticks, playerId)
        _toggleEmitters(cloud, playerPos)
        level = max(level, Rules.darkness(ticks, cloud.lifetime) * ((1.0 - Rules.flash(ticks)) if flash else 1.0))
        if cloud.finished(ticks):
            _clouds.remove(cloud)
    _applyDarkness(level)


def active():
    return [(cloud.entityId, cloud.lifetime, cloud.started) for cloud in _clouds]
