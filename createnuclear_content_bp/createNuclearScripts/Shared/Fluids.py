# -*- coding: utf-8 -*-

FLUIDS = (
    ("createnuclear:uranium", "createnuclear:flowing_uranium", "createnuclear:uranium_bucket",
     "textures/createnuclear/fluid/uranium_still"),
    ("createnuclear:thorium", "createnuclear:flowing_thorium", "createnuclear:thorium_bucket",
     "textures/createnuclear/fluid/thorium_still"),
    ("createnuclear:nitrogen", "createnuclear:flowing_nitrogen", "createnuclear:nitrogen_bucket",
     "textures/createnuclear/fluid/nitrogen_still"),
)
BUCKET_AMOUNT = 1000
EMPTY_BUCKET = "minecraft:bucket"


def langKey(fluid):
    namespace, _, name = fluid.partition(":")
    return "fluid.%s.%s" % (namespace, name)


BUCKET_SOURCES = dict((bucket, fluid) for fluid, _flowing, bucket, _texture in FLUIDS)
BUCKET_SOUNDS = {
    "createnuclear:uranium": ("bucket.empty_lava", "bucket.fill_lava"),
    "createnuclear:thorium": ("bucket.empty_lava", "bucket.fill_lava"),
    "createnuclear:nitrogen": ("bucket.empty_fish", "bucket.fill_fish"),
}
BUCKET_EMPTY_SOUNDS = dict((bucket, BUCKET_SOUNDS[fluid][0]) for fluid, _flowing, bucket, _texture in FLUIDS)

VAPORIZING_FLUIDS = frozenset(("createnuclear:nitrogen",))
BUCKET_TAKING_BLOCKS = frozenset(("createnuclear:reactor_fluid_input",))
ULTRAWARM_DIMENSIONS = frozenset((1,))
VAPORIZE_SOUND = "random.fizz"
VAPORIZE_PARTICLE = "minecraft:water_evaporation_bucket_emitter"
VAPORIZE_RPC = "CreateNuclearVaporizeSmoke"


FOG_START = -8.0
FLUID_FOG = {
    "createnuclear:uranium": (0x38FF08, 96.0 / 32),
    "createnuclear:thorium": (0x38F9FF, 96.0 / 32),
    "createnuclear:nitrogen": (0x23ECD5, 96.0 / 16),
}
LIQUID_BLOCKS = dict((name, fluid) for fluid, flowing, _bucket, _texture in FLUIDS for name in (fluid, flowing))

ENGINE_EMPTY_SOUND = "bucket.empty_water"
ENGINE_FILL_SOUND = "bucket.fill_water"
SOUND_SWAP_RPC = "CreateNuclearBucketSoundSwap"
SOUND_SWAP_SECONDS = 0.5
SOUND_SWAP_RANGE = 1.5
SOUND_SWAP_LISTENERS = 24.0
SOUND_SWAPS = frozenset([(ENGINE_EMPTY_SOUND, empty) for empty, _fill in BUCKET_SOUNDS.values()]
                        + [(ENGINE_FILL_SOUND, fill) for _empty, fill in BUCKET_SOUNDS.values()])


def liquidHeight(depth, covered):
    if covered:
        return 1.0
    return (8 - depth if 0 <= depth < 8 else 8) / 9.0


def fogColor(rgb):
    return ((rgb >> 16 & 255) / 255.0, (rgb >> 8 & 255) / 255.0, (rgb & 255) / 255.0, 1.0)


def bucketSoundSwap(itemName, blockName):
    if blockName in BUCKET_TAKING_BLOCKS:
        return None
    fluid = BUCKET_SOURCES.get(itemName)
    if fluid is not None:
        return ENGINE_EMPTY_SOUND, BUCKET_SOUNDS[fluid][0]
    fluid = LIQUID_BLOCKS.get(blockName) if itemName == EMPTY_BUCKET else None
    if fluid is not None:
        return ENGINE_FILL_SOUND, BUCKET_SOUNDS[fluid][1]
    return None


def vaporizes(fluid, dimensionId):
    return fluid in VAPORIZING_FLUIDS and dimensionId in ULTRAWARM_DIMENSIONS


def vaporizePitch(first, second):
    return 2.6 + (first - second) * 0.8
