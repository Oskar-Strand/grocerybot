"""Kamploggen: skriver en lesbar fil i simulatoren, fjerner hemmeligheter, og analysen tåler den."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import analyze_ranked  # noqa: E402
import ranklog  # noqa: E402
from sim.runner import load_bot, run_match  # noqa: E402


class RankLog(unittest.TestCase):
    def test_scrub_removes_secrets(self):
        clean = ranklog.scrub({"token": "x", "seat_key": "y", "a": [{"apiKey": 1, "b": 2}], "score": 3})
        self.assertEqual(clean, {"a": [{"b": 2}], "score": 3})

    def test_log_in_simulator(self):
        folder = tempfile.mkdtemp(prefix="ranklog-test-")
        log = ranklog.Logger(folder=folder, stamp="test", enabled=True)
        bot = load_bot(ROOT / "ai.py")
        run_match(bot, 2, "oslo", ticks=40, opponents=2, rival_class=bot, log=log)
        records = ranklog.read(log.path)
        kinds = [r["type"] for r in records]
        self.assertEqual(kinds[0], "match_start")
        self.assertEqual(kinds.count("tick"), 40)
        self.assertEqual(kinds[-1], "game_over")
        self.assertTrue(all("actions" in r for r in records if r["type"] == "tick"))
        summary, detail = analyze_ranked.analyse(log.path)
        self.assertEqual(summary["ticks"], 40)
        self.assertEqual(len(summary["rivals"]), 2)
        os.remove(log.path)


if __name__ == "__main__":
    unittest.main()
