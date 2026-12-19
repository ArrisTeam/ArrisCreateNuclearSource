# -*- coding: utf-8 -*-
from ..QuModLibs.Systems.Loader.Server import LoaderSystem

from ..CreateSDK import Presence
from . import IrradiatedLandRpc
from . import NuclearExplosionRpc
from . import WorldSettings
from .Registrations import STEPS

Presence.attach(LoaderSystem.getSystem(), "server", STEPS)
