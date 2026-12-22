# -*- coding: utf-8 -*-

STEPS = [
    ("local_comps", "Client.LocalComps:register", None),
    ("fluids", "Client.Fluids:register", "fluid_registry"),
    ("bucket_sounds", "Client.BucketSounds:register", None),
    ("fan_types", "Client.FanTypes:register", "fan_type_visuals"),
    ("uranium_ore", "Client.UraniumOre:register", None),
    ("armor_goggles", "Client.Armor:register", "goggle_wearables"),
    ("armor_skin_layers", "Client.ArmorSkin:register", None),
    ("enriching", "Client.Enriching:register", None),
    ("reactor", "Client.Reactor:register", None),
    ("reactor_frames", "Client.ReactorFrames:register", "fluid_column_style"),
    ("connected_textures", "Shared.CasingRegistration:register", None),
    ("reactor_blueprint", "Client.ReactorBlueprint:register", None),
    ("nuclear_explosion", "Client.NuclearExplosion:register", None),
    ("settings_page", "Client.SettingsPage:register", None),
    ("irradiated_land", "Client.IrradiatedLand:register", None),
    ("tipped_arrows", "Client.TippedArrows:register", None),
    ("hud_overlays", "Client.HudOverlays:register", None),
    ("ponder", "Client.Ponder:register", None),
    ("copycat_materials", "Shared.CopycatMaterials:register", None),
]
