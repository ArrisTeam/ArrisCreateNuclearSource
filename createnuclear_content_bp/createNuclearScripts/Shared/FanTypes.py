# -*- coding: utf-8 -*-

OWNER = "createnuclear"
SNOW_POWDER = "createnuclear:snow_powder"
ENRICHED = "createnuclear:enriched"

FIREWORK_PARTICLE = "createnuclear:firework_spark"
ASH_PARTICLE = "createnuclear:enriched_ash"
IRRADIATED_PARTICLE = "createnuclear:enriched_irradiated"

PRIORITY = 301
LIMITS = (1, 0, 12, 0)
FIRE_RESISTANT_ITEMS = ("createnuclear:biome_irradiation_extractor",)

TYPES = {
    SNOW_POWDER: {
        "catalysts": ["minecraft:powder_snow"],
        "entityEffects": [{"effect": "slowness", "durationTicks": 10, "amplifier": 0, "showParticles": True}],
        "airColors": (0x000000, 0x49FFFB),
        "airParticles": [("minecraft:snowflake_particle", 1.0 / 128.0, 0.125), ("minecraft:sneeze", 1.0 / 32.0, 0.125)],
        "itemParticles": [("minecraft:snowflake_particle", 1.0 / 8.0, 0.0, 0.15),
                          ("minecraft:sneeze", 1.0 / 16.0, 0.0, 0.15)],
        "jeiTitleKey": "createnuclear.snow_powder.fan.recipe",
        "jeiCatalyst": "minecraft:powder_snow_bucket",
    },
    ENRICHED: {
        "catalysts": ["createnuclear:enriching_fire"],
        "stateCatalysts": [("createnuclear:enriching_campfire", {"createnuclear:lit": [True]})],
        "transparentBlocks": ["createnuclear:enriching_campfire"],
        "entityEffects": [],
        "radiation": {"dose": 5.0, "ticks": 10, "damage": 1.0},
        "airColors": (0x000000, 0x126568),
        "airParticles": [(ASH_PARTICLE, 1.0 / 128.0, 0.125), (IRRADIATED_PARTICLE, 1.0 / 32.0, 0.125)],
        "itemParticles": [("minecraft:villager_angry", 1.0 / 8.0, 0.0, 0.15), (FIREWORK_PARTICLE, 1.0 / 16.0, 0.0, 0.15)],
        "jeiTitleKey": "createnuclear.enriched.fan.recipe",
        "jeiCatalyst": "createnuclear:enriching_campfire",
    },
}
