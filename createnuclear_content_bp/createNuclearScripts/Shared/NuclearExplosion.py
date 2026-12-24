# -*- coding: utf-8 -*-

import bisect
import math

CHUNK_SPAN = 15
FIRE_CHANCE = 0.15
MIN_TICKS = 40
CUBES_PER_TICK = 3
SYNCED_SPEED = 3.9
NOISE_BOUND = 1.05

_P = (
    151, 160, 137, 91, 90, 15, 131, 13, 201, 95, 96, 53, 194, 233, 7, 225, 140, 36, 103, 30, 69, 142, 8, 99, 37, 240,
    21, 10, 23, 190, 6, 148, 247, 120, 234, 75, 0, 26, 197, 62, 94, 252, 219, 203, 117, 35, 11, 32, 57, 177, 33, 88,
    237, 149, 56, 87, 174, 20, 125, 136, 171, 168, 68, 175, 74, 165, 71, 134, 139, 48, 27, 166, 77, 146, 158, 231, 83,
    111, 229, 122, 60, 211, 133, 230, 220, 105, 92, 41, 55, 46, 245, 40, 244, 102, 143, 54, 65, 25, 63, 161, 1, 216,
    80, 73, 209, 76, 132, 187, 208, 89, 18, 169, 200, 196, 135, 130, 116, 188, 159, 86, 164, 100, 109, 198, 173, 186,
    3, 64, 52, 217, 226, 250, 124, 123, 5, 202, 38, 147, 118, 126, 255, 82, 85, 212, 207, 206, 59, 227, 47, 16, 58, 17,
    182, 189, 28, 42, 223, 183, 170, 213, 119, 248, 152, 2, 44, 154, 163, 70, 221, 153, 101, 155, 167, 43, 172, 9, 129,
    22, 39, 253, 19, 98, 108, 110, 79, 113, 224, 232, 178, 185, 112, 104, 218, 246, 97, 228, 251, 34, 242, 193, 238,
    210, 144, 12, 191, 179, 162, 241, 81, 51, 145, 235, 249, 14, 239, 107, 49, 192, 214, 31, 181, 199, 106, 157, 184,
    84, 204, 176, 115, 121, 50, 45, 127, 4, 150, 254, 138, 236, 205, 93, 222, 114, 67, 29, 24, 72, 243, 141, 128, 195,
    78, 66, 215, 61, 156, 180,
)
_PERM = _P + _P
_PERM_MOD12 = tuple(value % 12 for value in _PERM)
_GRAD3 = ((1, 1, 0), (-1, 1, 0), (1, -1, 0), (-1, -1, 0), (1, 0, 1), (-1, 0, 1), (1, 0, -1), (-1, 0, -1),
          (0, 1, 1), (0, -1, 1), (0, 1, -1), (0, -1, -1))
_GX = tuple(_GRAD3[value][0] for value in _PERM_MOD12)
_GY = tuple(_GRAD3[value][1] for value in _PERM_MOD12)
_GZ = tuple(_GRAD3[value][2] for value in _PERM_MOD12)
_F3 = 1.0 / 3.0
_G3 = 1.0 / 6.0
_G3_TWICE = 2.0 * _G3


def noise3(xin, yin, zin):
    s = (xin + yin + zin) * _F3
    value = xin + s
    i = int(value)
    if value < i:
        i -= 1
    value = yin + s
    j = int(value)
    if value < j:
        j -= 1
    value = zin + s
    k = int(value)
    if value < k:
        k -= 1
    t = (i + j + k) * _G3
    x0, y0, z0 = xin - (i - t), yin - (j - t), zin - (k - t)
    if x0 >= y0:
        if y0 >= z0:
            i1, j1, k1, i2, j2, k2 = 1, 0, 0, 1, 1, 0
        elif x0 >= z0:
            i1, j1, k1, i2, j2, k2 = 1, 0, 0, 1, 0, 1
        else:
            i1, j1, k1, i2, j2, k2 = 0, 0, 1, 1, 0, 1
    elif y0 < z0:
        i1, j1, k1, i2, j2, k2 = 0, 0, 1, 0, 1, 1
    elif x0 < z0:
        i1, j1, k1, i2, j2, k2 = 0, 1, 0, 0, 1, 1
    else:
        i1, j1, k1, i2, j2, k2 = 0, 1, 0, 1, 1, 0
    x1, y1, z1 = x0 - i1 + _G3, y0 - j1 + _G3, z0 - k1 + _G3
    x2, y2, z2 = x0 - i2 + _G3_TWICE, y0 - j2 + _G3_TWICE, z0 - k2 + _G3_TWICE
    x3, y3, z3 = x0 - 0.5, y0 - 0.5, z0 - 0.5
    ii, jj, kk = i & 255, j & 255, k & 255
    perm, gx, gy, gz = _PERM, _GX, _GY, _GZ
    g = ii + perm[jj + perm[kk]]
    t = 0.6 - x0 * x0 - y0 * y0 - z0 * z0
    if t < 0.0:
        n0 = 0.0
    else:
        t *= t
        n0 = t * t * (gx[g] * x0 + gy[g] * y0 + gz[g] * z0)
    g = ii + i1 + perm[jj + j1 + perm[kk + k1]]
    t = 0.6 - x1 * x1 - y1 * y1 - z1 * z1
    if t < 0.0:
        n1 = 0.0
    else:
        t *= t
        n1 = t * t * (gx[g] * x1 + gy[g] * y1 + gz[g] * z1)
    g = ii + i2 + perm[jj + j2 + perm[kk + k2]]
    t = 0.6 - x2 * x2 - y2 * y2 - z2 * z2
    if t < 0.0:
        n2 = 0.0
    else:
        t *= t
        n2 = t * t * (gx[g] * x2 + gy[g] * y2 + gz[g] * z2)
    g = ii + 1 + perm[jj + 1 + perm[kk + 1]]
    t = 0.6 - x3 * x3 - y3 * y3 - z3 * z3
    if t < 0.0:
        n3 = 0.0
    else:
        t *= t
        n3 = t * t * (gx[g] * x3 + gy[g] * y3 + gz[g] * z3)
    return 32.0 * (n0 + n1 + n2 + n3)


def sampleNoise3D(x, y, z, rate):
    return noise3((x + rate) / rate, (y + rate) / rate, (z + rate) / rate)


def smin(a, b, k):
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * k * 0.25


def width(noise):
    return (noise - 0.5) * 0.45 + 0.55


def yDist(dy, radius):
    return smin(0.6 - abs(dy) / float(radius), 0.6, 0.2)


def chunksAffected(size):
    return int(math.ceil(size))


def radiusOf(size):
    return chunksAffected(size) * CHUNK_SPAN


def origin(controllerPos):
    return controllerPos[0] + 0.5, controllerPos[1] + 15.0, controllerPos[2] - 2.0


def blockOf(pos):
    return int(math.floor(pos[0])), int(math.floor(pos[1])), int(math.floor(pos[2]))


def carves(x, y, z, center, radius):
    target = yDist(center[1] - y, radius) * (1.0 + width(sampleNoise3D(x, y, z, float(radius)))) * radius * radius
    return (x - center[0]) ** 2 + 1 + (z - center[2]) ** 2 <= target


class Crater(object):

    def __init__(self, center, size, minY, maxY):
        self.center = center
        self.radius = radiusOf(size)
        self.rate = float(self.radius)
        self.minY, self.maxY = minY, maxY
        self.outer = 1.0 + width(NOISE_BOUND)
        self.inner = 1.0 + width(-NOISE_BOUND)
        squared = float(self.radius * self.radius)
        self.thresholds = []
        for dy in range(int(math.ceil(0.6 * self.radius)) + 1):
            threshold = yDist(dy, self.radius) * squared
            if threshold <= 0:
                break
            self.thresholds.append(threshold)
        self._keys = [-threshold * self.outer for threshold in self.thresholds]
        self.columns = self._columns()

    def _columns(self):
        if not self.thresholds:
            return []
        limit = self.thresholds[0] * self.outer
        span = int(math.sqrt(limit)) + 1
        ordered = []
        for dx in range(-span, span + 1):
            for dz in range(-span, span + 1):
                d2 = dx * dx + dz * dz + 1
                if d2 <= limit:
                    ordered.append((d2, dx, dz))
        ordered.sort()
        cx, cz = self.center[0], self.center[2]
        return [(cx + dx, cz + dz, d2) for d2, dx, dz in ordered]

    def reach(self, d2):
        return bisect.bisect_right(self._keys, -d2) - 1

    def cells(self, x, z, d2):
        reach = self.reach(d2)
        if reach < 0:
            return []
        cy, rate, inner, thresholds = self.center[1], self.rate, self.inner, self.thresholds
        noiseX, noiseZ = (x + rate) / rate, (z + rate) / rate
        out = []
        for y in range(min(self.maxY, cy + reach), max(self.minY, cy - reach) - 1, -1):
            threshold = thresholds[abs(cy - y)]
            if d2 <= threshold * inner or d2 <= threshold * (1.0 + ((noise3(noiseX, (y + rate) / rate, noiseZ) - 0.5) * 0.45
                                                                    + 0.55)):
                out.append(y)
        return out

    def carvesCell(self, x, y, z):
        if not self.minY <= y <= self.maxY:
            return False
        dy = abs(self.center[1] - y)
        if dy >= len(self.thresholds):
            return False
        d2 = (x - self.center[0]) ** 2 + (z - self.center[2]) ** 2 + 1
        threshold = self.thresholds[dy]
        if d2 > threshold * self.outer:
            return False
        return d2 <= threshold * self.inner or d2 <= threshold * (1.0 + width(sampleNoise3D(x, y, z, self.rate)))


def activeTicks(size, griefing):
    if not griefing:
        return MIN_TICKS
    cubes = (2 * chunksAffected(size) + 1) ** 3
    return max(MIN_TICKS, 1 + (cubes + CUBES_PER_TICK - 1) // CUBES_PER_TICK)


def killBox(originPos, radius):
    x, y, z = originPos
    half = radius * 1.5 + 0.1
    return (x - half, y - radius * 0.6, z - half), (x + half, y + 0.2 + radius * 0.6, z + half)


def damageAt(distance, size, radius):
    maximum = radius * 1.5 + 1.0
    base = 100.0 if size <= 1.5 else 100.0 + (size - 1.5) * 400.0
    return (maximum - distance) / maximum * base


def blast(originPos, entityPos, size, radius, isPlayer, immune):
    dx, dy, dz = entityPos[0] - originPos[0], entityPos[1] - originPos[1], entityPos[2] - originPos[2]
    damage = damageAt(math.sqrt(dx * dx + dy * dy + dz * dz), size, radius)
    fling = size * 0.33 * (0.5 if isPlayer else 1.0)
    if damage > 0 and immune:
        damage *= 0.25
        fling *= 0.1
    dy += 0.3
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    if length < 1.0e-4:
        return damage, (0.0, 0.0, 0.0)
    scale = damage * 0.1 * fling / length
    return damage, (dx * scale, dy * scale, dz * scale)


def syncedMotion(motion):
    return tuple(max(-SYNCED_SPEED, min(SYNCED_SPEED, value)) for value in motion)


def cloudHeight(originY, radius, minY, destroyable):
    y = int(math.ceil(originY))
    while y > minY and y > originY - radius / 2.0 and destroyable(y):
        y -= 1
    return y + 2


CLOUD_LIFETIME_PER_SIZE = 133.33
CLOUD_SCALE_BONUS = 0.2
BALL_TICKS = 10
CLOUD_FADE_TICKS = 10
SOUND_START_TICK = 12
RINGING_FADES_AT, RINGING_TICKS = 118, 178
RUMBLE_FADE_TICKS = 100
MAIN_CUT_BEFORE_END = 20
DARK_LINGER_TICKS = 70
DARK_RISE, DARK_DECAY = 0.3, 0.0125
FLASH_SECONDS = (0.1, 1.15, 1.0)
RINGING_RANGE = 320.0


def cloudLifetime(size):
    return int(math.ceil(CLOUD_LIFETIME_PER_SIZE * size))


def cloudScale(size):
    return size + CLOUD_SCALE_BONUS


def darkness(ticks, lifetime):
    if ticks <= 0:
        return 0.0
    hold = lifetime + DARK_LINGER_TICKS - 1
    if ticks <= hold:
        return min(1.0, DARK_RISE + (DARK_RISE - DARK_DECAY) * (ticks - 1))
    return max(0.0, 1.0 - DARK_DECAY * (ticks - hold))


def flash(ticks):
    if ticks < 0:
        return 0.0
    if ticks < 2:
        return 0.4 * (ticks + 1)
    return max(0.0, min(1.0, 1.0 - 0.05 * (ticks - 24)))


def shakeTicks(lifetime):
    return lifetime + DARK_LINGER_TICKS


def mainSoundTicks(lifetime):
    return lifetime - MAIN_CUT_BEFORE_END

