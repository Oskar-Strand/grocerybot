"""v6 i ranked: overlever en feil midt i kampen, en ny bot midt i kampen, og en ny tilkobling gjennom play_logged.py."""
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["GB_DETERMINISTIC"] = "1"
from sim.runner import load_bot, run_match  # noqa: E402

V6 = load_bot(ROOT / "bots" / "v6.py")
TICKS, BREAK = 120, 60


class Robust(unittest.TestCase):
    def test_survives_an_error(self):
        """Én tick med feil gir bare wait-handlinger; boten claimer og leverer videre etterpå."""
        seen = {}

        class Faulty(V6):
            def _actions(self, state):
                if state["tick"] == BREAK:
                    raise RuntimeError("testfeil")
                actions = super()._actions(state)
                if state["tick"] > BREAK:
                    seen["claims_after"] = seen.get("claims_after", 0) + sum(a.get("type") == "claim" for a in actions)
                return actions

        normal, _ = run_match(V6, 4, "oslo", ticks=TICKS, opponents=2, rival_class=V6)
        faulty, _ = run_match(Faulty, 4, "oslo", ticks=TICKS, opponents=2, rival_class=V6)
        self.assertGreater(seen.get("claims_after", 0), 0)
        self.assertGreater(faulty["orders"]["delivered"], 0.8 * normal["orders"]["delivered"])

    def test_new_bot_mid_match(self):
        """Startes boten på nytt midt i kampen (ny prosess etter brudd), spiller den videre fra tilstanden."""
        seen = {}

        class Restarted:
            def __init__(self, start):
                self.start, self.bot = start, V6(start)

            def actions(self, state):
                if state["tick"] == BREAK:
                    self.bot = V6(json.loads(json.dumps(self.start)))
                actions = self.bot.actions(state)
                if state["tick"] > BREAK:
                    seen["dispatch_after"] = seen.get("dispatch_after", 0) + sum(a.get("type") == "dispatch" for a in actions)
                return actions

        normal, _ = run_match(V6, 4, "oslo", ticks=TICKS, opponents=2, rival_class=V6)
        restarted, _ = run_match(Restarted, 4, "oslo", ticks=TICKS, opponents=2, rival_class=V6)
        self.assertGreater(seen.get("dispatch_after", 0), 0)
        self.assertGreater(restarted["orders"]["delivered"], 0.8 * normal["orders"]["delivered"])

    def test_play_logged_reconnect(self):
        """play_logged.py får match_start på nytt midt i strømmen og en ødelagt linje: svarer på hver state, uten feil, og logger versjonen."""
        lines = []

        class Recorder(V6):
            def __init__(self, start):
                super().__init__(start)
                lines.append(json.dumps(start))

            def actions(self, state):
                lines.append(json.dumps(state))
                return super().actions(state)

        run_match(Recorder, 4, "oslo", ticks=40, opponents=2, rival_class=V6)
        start, states = lines[0], lines[1:]
        stream = [start] + states[:20] + ["{ikke json", start] + states[20:] + [json.dumps({"type": "game_over"})]
        folder = tempfile.mkdtemp(prefix="v6-reconnect-")
        env = {k: v for k, v in os.environ.items() if not k.startswith("GB_")}
        env.update(GB_LOG_DIR=folder, GB_LOG_STAMP="test")
        done = subprocess.run([sys.executable, "-u", str(ROOT / "play_logged.py")], input="\n".join(stream) + "\n",
                              capture_output=True, text=True, timeout=300, env=env)
        replies = [json.loads(line) for line in done.stdout.splitlines()]
        self.assertEqual([r["tick"] for r in replies], [json.loads(s)["tick"] for s in states])
        self.assertNotIn("Traceback", done.stderr)
        self.assertIn("ny tilkobling, samme bot spiller videre", done.stderr)
        log = next(Path(folder).glob("*.jsonl.gz"))
        first = json.loads(gzip.open(log, "rt").readline())
        self.assertEqual(first.get("bot"), "v6")


if __name__ == "__main__":
    unittest.main()
