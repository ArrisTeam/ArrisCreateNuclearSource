# -*- coding: utf-8 -*-
from ..QuModLibs.Systems.Loader.Client import LoaderSystem

from ..CreateSDK import Presence
from . import NuclearExplosion
from . import SettingsPage
from . import TippedArrows
from . import BucketSounds
from . import ReactorAlarmSounds
from . import HudOverlays
from . import RadiationHearts
from .Registrations import STEPS

Presence.attach(LoaderSystem.getSystem(), "client", STEPS)
