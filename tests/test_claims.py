"""Starten av kampen: alle fem biler claimer på tick 0, og en bil som tapte alt prøver igjen (GB_DOCKFIX=1).
Feilen ble funnet i ranked 2026-12-22: bare t1-t3 claimet på tick 0, og t3-t5 sto tomme til tick 36."""
import copy
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sim.engine import simulation  # noqa: E402
from sim.runner import load_bot  # noqa: E402


def fixed_bot():
    saved = {k: os.environ.get(k) for k in ("GB_DOCKFIX", "GB_DETERMINISTIC")}
    os.environ.update(GB_DOCKFIX="1", GB_DETERMINISTIC="1")
    try:
        return load_bot(ROOT / "ai.py")
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def first_state(players=9, seed=1, town="oslo"):
    ids = [{"id": "you", "name": "You"}] + [{"id": f"rival{i}", "name": f"R{i}"} for i in range(1, players)]
    state = simulation.create_match(seed=seed, players=ids, difficulty="medium", town=town)
    start = json.loads(json.dumps(simulation.match_start(state, "you")))
    observed = json.loads(json.dumps({**simulation.observe(state, "you", copy=False), "response_ms": 1000}))
    return start, observed


def claims(actions):
    out = {}
    for a in actions:
        if a.get("type") == "claim":
            out.setdefault(a["truck"], []).append(a["order"])
    return out


class StartOfMatch(unittest.TestCase):
    def test_all_five_trucks_claim_on_tick_0(self):
        start, state = first_state()
        bot = fixed_bot()(start)
        got = claims(bot.actions(state))
        trucks = [t["id"] for t in state["trucks"] if t["owner"] == "you"]
        self.assertEqual(sorted(got), sorted(trucks), f"claims på tick 0: {got}")

    def test_truck_that_lost_everything_tries_again(self):
        start, state = first_state()
        bot = fixed_bot()(start)
        sent = bot.actions(state)
        board = [o for o in state["orders"] if o["status"] == "open"]
        # tick 1: rivalene vant alle kappløpene, og alle ordrene er borte
        lost = copy.deepcopy(state)
        lost["tick"] = 1
        lost["orders"] = []
        lost["rejected"] = [{"action": i, "reason": "Contested claim won by another action"} for i, a in enumerate(sent) if a.get("type") == "claim"]
        self.assertEqual(claims(bot.actions(lost)), {})
        # tick 2: ingenting nytt; tick 3: tre nye ordrer kommer
        quiet = copy.deepcopy(lost)
        quiet["tick"], quiet["rejected"] = 2, []
        bot.actions(quiet)
        fresh = copy.deepcopy(quiet)
        fresh["tick"] = 3
        fresh["orders"] = [dict(o, released_tick=3, expires_tick=48) for o in board[:3]]
        self.assertTrue(claims(bot.actions(fresh)), "en tom, dokket bil skal claime når nye ordrer kommer")


if __name__ == "__main__":
    unittest.main()
