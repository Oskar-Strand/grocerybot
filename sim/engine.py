"""Loads the official game engine from the installed `grocerybot` command.

The rules are not re-implemented here: the player client (grocerybot.pyz) contains the same
engine the server runs, so the simulator cannot drift from the real game. Nothing from it is
copied into this repository.
"""
import os
from pathlib import Path
import sys

PYZ = Path(os.environ.get("GROCERYBOT_PYZ", Path.home() / ".local/share/grocerybot/cli/grocerybot.pyz"))
if not PYZ.exists():
    raise SystemExit(f"Fant ikke {PYZ}. Installer klienten (se README.md) eller sett GROCERYBOT_PYZ.")
if str(PYZ) not in sys.path:
    sys.path.insert(0, str(PYZ))

from engine import bots, match, network, simulation, towns  # noqa: E402,F401
from engine.rules import ENGINE_VERSION  # noqa: E402,F401

towns.CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "grocerybot" / "towns"


def require_town(town):
    if town not in towns.town_ids():
        raise SystemExit(f"Ukjent by {town!r}. Velg blant: {', '.join(towns.town_ids())}")
    if not towns.map_available(town):
        raise SystemExit(f"Kartet for {town} er ikke lastet ned. Kjør: grocerybot practice --town {town} --ticks 1")
