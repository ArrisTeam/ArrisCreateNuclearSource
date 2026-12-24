# -*- coding: utf-8 -*-

import math
from collections import OrderedDict

CASING = "createnuclear:reactor_casing"
CORE = "createnuclear:reactor_core"
COOLER = "createnuclear:reactor_cooler"
FRAME = "createnuclear:reactor_frame"
CONTROLLER = "createnuclear:reactor_controller"
ROD_INPUT = "createnuclear:reactor_rod_input"
FLUID_INPUT = "createnuclear:reactor_fluid_input"
OUTPUT = "createnuclear:reactor_output"
ALARM = "createnuclear:reactor_alarm"
PARTS_OF_STRUCTURE = frozenset((CASING, CORE, COOLER, FRAME, ROD_INPUT, FLUID_INPUT, OUTPUT, ALARM))

ASSEMBLED = "createnuclear:assembled"
ACTIVE = "createnuclear:active"
PART = "createnuclear:part"
FRAME_FLUID = "createnuclear:fluid"
FRAME_LEVEL = "createnuclear:level"
FRAME_FLUIDS = OrderedDict([("minecraft:water", "water"), ("createnuclear:nitrogen", "nitrogen"),
                            ("createnuclear:uranium", "uranium"), ("createnuclear:thorium", "thorium")])
FRAME_NO_FLUID = "none"
FRAME_LEVEL_MAX = 16
FRAME_LEVEL_STATES = 16
FRAME_FLUID_BOUNDS = {"start": (0.0, 9.0), "middle": (0.0, 16.0), "end": (4.0, 16.0), "none": (2.9, 9.9)}
FRAME_LIQUID_BOTTOM = 4.0
FRAME_LIQUID_TOP = 9.0
FRAME_FILL_STEPS = 4096
FRAME_PARTS = ("none", "start", "middle", "end")

PATTERNS = OrderedDict([
    (5, ([("OOOOO", "OAAAO", "OAAAO", "OAAAO", "OOOOO")]
         + [("OABAO", "ADDDA", "BDCDB", "ADDDA", "OABAO")] * 2
         + [("OABAO", "ADDDA", "BDCDB", "ADDDA", "OA*AO")]
         + [("OABAO", "ADDDA", "BDCDB", "ADDDA", "OABAO")] * 2
         + [("OOOOO", "OAAAO", "OAAAO", "OAAAO", "OOOOO")])),
    (7, ([("OOOOOOO", "OAAAAAO", "OAAAAAO", "OAAAAAO", "OAAAAAO", "OAAAAAO", "OOOOOOO")]
         + [("OABABAO", "ADDDDDA", "BDCDCDB", "ADDDDDA", "BDCDCDB", "ADDDDDA", "OABABAO")] * 3
         + [("OABABAO", "ADDDDDA", "BDCDCDB", "ADDDDDA", "BDCDCDB", "ADDDDDA", "OAB*BAO")]
         + [("OABABAO", "ADDDDDA", "BDCDCDB", "ADDDDDA", "BDCDCDB", "ADDDDDA", "OABABAO")] * 3
         + [("OOOOOOO", "OAAAAAO", "OAAAAAO", "OAAAAAO", "OAAAAAO", "OAAAAAO", "OOOOOOO")])),
    (9, ([("OOOOOOOOO",) + ("OAAAAAAAO",) * 7 + ("OOOOOOOOO",)]
         + [("OBAABAABO", "BDDDDDDDB", "ADCDCDCDA", "ADDDDDDDA", "BDCDCDCDB", "ADDDDDDDA", "ADCDCDCDA", "BDDDDDDDB",
             "OBAABAABO")] * 4
         + [("OBAABAABO", "BDDDDDDDB", "ADCDCDCDA", "ADDDDDDDA", "BDCDCDCDB", "ADDDDDDDA", "ADCDCDCDA", "BDDDDDDDB",
             "OBAA*AABO")]
         + [("OBAABAABO", "BDDDDDDDB", "ADCDCDCDA", "ADDDDDDDA", "BDCDCDCDB", "ADDDDDDDA", "ADCDCDCDA", "BDDDDDDDB",
             "OBAABAABO")] * 4
         + [("OOOOOOOOO",) + ("OAAAAAAAO",) * 7 + ("OOOOOOOOO",)])),
])
LEGEND = {
    "A": frozenset((CASING, OUTPUT, ROD_INPUT, FLUID_INPUT, ALARM)),
    "B": frozenset((FRAME,)),
    "C": frozenset((CORE,)),
    "D": frozenset((COOLER,)),
    "*": frozenset((CONTROLLER,)),
    "O": frozenset((CASING,)),
}
DIRECTIONS = ("north", "west", "east", "south")
QUARTER_TURNS = {"south": 0, "west": 1, "north": 2, "east": 3}
COUNTER_CLOCKWISE = {"north": "west", "west": "south", "south": "east", "east": "north"}
DIRECTION_STEPS = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
OPPOSITE = {"north": "south", "south": "north", "west": "east", "east": "west"}
SCAN = (9, 5, 9)


def offsets(size):
    aisles = list(reversed(PATTERNS[size]))
    star = None
    for y, aisle in enumerate(aisles):
        for x, row in enumerate(aisle):
            z = row.find("*")
            if z >= 0:
                star = (x, y, z)
    out = []
    for y, aisle in enumerate(aisles):
        for x, row in enumerate(aisle):
            for z, char in enumerate(row):
                if char in LEGEND:
                    out.append((char, (x - star[0], y - star[1], z - star[2])))
    return out


_OFFSETS = dict((size, offsets(size)) for size in PATTERNS)


def rotate(offset, turns):
    x, y, z = offset
    for _ in range(turns % 4):
        x, z = -z, x
    return x, y, z


def misfit(blockAt, size, direction, start=0):
    turns, cells, index = QUARTER_TURNS[direction], _OFFSETS[size], start
    for _cell in cells:
        char, offset = cells[index]
        if blockAt(rotate(offset, turns)) not in LEGEND[char]:
            return index
        index = index + 1 if index + 1 < len(cells) else 0
    return None


def findStructure(blockAt, misfits=None):
    misfits = {} if misfits is None else misfits
    for direction in DIRECTIONS:
        for size in PATTERNS:
            wrong = misfit(blockAt, size, direction, misfits.get((direction, size), 0))
            if wrong is None:
                return size, COUNTER_CLOCKWISE[direction]
            misfits[(direction, size)] = wrong
    return None


def bounds(center, size, facing):
    radius = (size - 1) // 2
    height = radius + 1
    depth = size - 1
    stepX, stepZ = DIRECTION_STEPS[OPPOSITE[facing]]
    axisX, axisZ = stepX * depth, stepZ * depth
    minX = center[0] + min(0, axisX) - (radius if axisX == 0 else 0)
    maxX = center[0] + max(0, axisX) + (radius if axisX == 0 else 0)
    minZ = center[2] + min(0, axisZ) - (radius if axisZ == 0 else 0)
    maxZ = center[2] + max(0, axisZ) + (radius if axisZ == 0 else 0)
    return (minX, center[1] - height, minZ), (maxX, center[1] + height, maxZ)


def inBounds(box, pos):
    if not box:
        return False
    low, high = box
    return all(low[axis] <= pos[axis] <= high[axis] for axis in range(3))


def shell(box):
    (minX, minY, minZ), (maxX, maxY, maxZ) = box
    for y in range(minY, maxY + 1):
        for x in range(minX, maxX + 1):
            for z in range(minZ, maxZ + 1):
                if y in (minY, maxY) or x in (minX, maxX) or z in (minZ, maxZ):
                    yield x, y, z


def inScanRange(controller, pos):
    return all(abs(controller[axis] - pos[axis]) <= SCAN[axis] for axis in range(3))


def controllerOffsets():
    found = set()
    for cells in _OFFSETS.values():
        for char, offset in cells:
            if char == "A":
                for turns in range(4):
                    dx, dy, dz = rotate(offset, turns)
                    found.add((-dx, -dy, -dz))
    return found


def framePositions(controllerPos, size, facing):
    direction = next(key for key, value in COUNTER_CLOCKWISE.items() if value == facing)
    x0, y0, z0 = controllerPos
    out = []
    for char, offset in _OFFSETS[size]:
        if char == "B":
            dx, dy, dz = rotate(offset, QUARTER_TURNS[direction])
            out.append((x0 + dx, y0 + dy, z0 + dz))
    return out


def frameLevels(positions, ratio):
    if not positions:
        return []
    ratio = max(0.0, min(1.0, ratio))
    bottom = min(pos[1] for pos in positions) * 16 + FRAME_LIQUID_BOTTOM
    top = max(pos[1] for pos in positions) * 16 + FRAME_LIQUID_TOP
    surface = bottom + ratio * (top - bottom)
    return [max(0, min(FRAME_LEVEL_MAX, int(math.ceil(surface - pos[1] * 16)))) for pos in positions]


def frameFill(amount, capacity):
    if capacity <= 0 or amount <= 0:
        return 0
    return max(1, min(FRAME_FILL_STEPS, int(math.ceil(float(amount) / capacity * FRAME_FILL_STEPS))))


def frameSurface(positions, fill):
    bottom = min(pos[1] for pos in positions) + FRAME_LIQUID_BOTTOM / 16.0
    top = max(pos[1] for pos in positions) + FRAME_LIQUID_TOP / 16.0
    return bottom + max(0.0, min(1.0, float(fill) / FRAME_FILL_STEPS)) * (top - bottom)


def frameRuns(positions):
    columns = {}
    for x, y, z in positions:
        columns.setdefault((x, z), []).append(y)
    runs = []
    for (x, z), ys in sorted(columns.items()):
        ys.sort()
        start = previous = ys[0]
        for y in ys[1:]:
            if y != previous + 1:
                runs.append((x, z, start, previous))
                start = y
            previous = y
        runs.append((x, z, start, previous))
    return runs


def runLiquid(lowY, lowPart, highY, highPart, surface):
    low = lowY + FRAME_FLUID_BOUNDS[lowPart][0] / 16.0
    high = highY + FRAME_FLUID_BOUNDS[highPart][1] / 16.0
    return low, max(0.0, min(high, surface) - low)


def frameLevelState(pixels):
    if pixels <= 0:
        return 0
    return max(1, min(FRAME_LEVEL_STATES - 1, int(pixels) - 1))


def frameStatePixels(state):
    return 0 if state <= 0 else int(state) + 1


def frameFluidTop(part, level):
    low, high = FRAME_FLUID_BOUNDS[part]
    top = min(high, float(level))
    return top if top > low else None


def framePart(aboveIsFrame, belowIsFrame):
    if aboveIsFrame and not belowIsFrame:
        return "end"
    if belowIsFrame and not aboveIsFrame:
        return "start"
    return "middle" if aboveIsFrame else "none"


def controllerModel(assembled, active):
    if not assembled:
        return "off"
    return "on" if active else "standby"


CARDINAL_CLOCKWISE = {"north": "east", "east": "south", "south": "west", "west": "north"}
VERTICAL_FACES = (0, 1)


def wrenchedCardinal(cardinal, clickedFace):
    if clickedFace not in VERTICAL_FACES:
        return cardinal
    return CARDINAL_CLOCKWISE.get(cardinal, cardinal)


def controllerWrenchable(assembled, hasBlueprint):
    return bool(assembled) and bool(hasBlueprint)


FACING_VECTORS = {"down": (0, -1, 0), "up": (0, 1, 0), "north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0),
                  "east": (1, 0, 0)}


def outputShaftTarget(pos, stateFacing):
    vector = FACING_VECTORS.get(stateFacing)
    if vector is None:
        return None
    dx, dy, dz = (-value for value in vector)
    axis = "x" if dx else ("y" if dy else "z")
    return (pos[0] + dx, pos[1] + dy, pos[2] + dz), axis


SHAFT = "create:shaft"


def outputShaftAssist(click):
    found = outputShaftTarget(click.pos, click.states.get("minecraft:facing_direction"))
    if found is None or not click.replaceable(found[0]):
        return None
    return found[0], SHAFT, {"create:axis": found[1], "create:mode": "block"}


def registerOutputAssist(ctx):
    from ..CreateSDK.AssistRules import register

    if register:
        register(OUTPUT, (SHAFT,), (OUTPUT,), outputShaftAssist)
