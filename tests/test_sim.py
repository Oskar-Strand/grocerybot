"""Simulatoren skal gi nøyaktig samme kamp som den offisielle klienten, og følge reglene."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sim.engine import match, simulation  # noqa: E402
from sim.runner import load_bot, run_match  # noqa: E402

TICKS = 150


class SameAsOfficial(unittest.TestCase):
    def test_same_score_as_the_official_match(self):
        for path in ("bots/v0_starter.py", "ai.py"):
            with self.subTest(bot=path):
                bot_class = load_bot(ROOT / path)
                result, _ = run_match(bot_class, 3, ticks=TICKS)
                official = match.Match("medium", 3, [{"id": "you", "name": "You"}], ticks=TICKS)
                bot = bot_class(json.loads(json.dumps(official.start("you"))))
                scores = []
                while not official.finished:
                    actions = bot.actions(json.loads(json.dumps(official.observation("you"))))
                    official.step({"you": actions}, {})
                    scores.append(official.state["players"]["you"]["score"])
                self.assertEqual(result["series"]["score"], scores)
                summary = official.report("you")["summary"]
                self.assertEqual(result["orders"]["delivered"], summary["delivered"])
                self.assertEqual(result["wasted"]["rejected"], sum(summary["rejected"].values()))

    def test_repeatable(self):
        bot_class = load_bot(ROOT / "ai.py")
        first, second = (run_match(bot_class, 5, ticks=TICKS)[0] for _ in range(2))
        self.assertEqual(first["series"]["score"], second["series"]["score"])


class Rules(unittest.TestCase):
    def setUp(self):
        self.state = simulation.create_match(seed=1, players=[{"id": "you"}], ticks=50)

    def act(self, *actions):
        self.state = simulation.step(self.state, {"you": list(actions)})
        return [r["reason"] for r in self.state["rejected"]["you"]]

    def place(self, robot, cell, items=()):
        self.state["players"]["you"]["bots"][robot].update(position=list(cell), inventory=list(items))

    def test_robots_block_each_other_in_id_order(self):
        self.place(0, (5, 6)), self.place(1, (6, 6))
        self.assertEqual(self.act({"bot": 0, "action": "move_right"}, {"bot": 1, "action": "move_right"}), ["Shop cell occupied"])
        self.place(0, (5, 6)), self.place(1, (4, 6))
        self.assertEqual(self.act({"bot": 0, "action": "move_right"}, {"bot": 1, "action": "move_right"}), [])

    def test_capacity_and_two_actions(self):
        item = self.state["shop"]["items"][0]
        self.place(0, (item["position"][0] - 1, item["position"][1]), ["milk", "milk"])
        pick = {"bot": 0, "action": "pick_up", "item_id": item["id"]}
        self.assertEqual(self.act(pick, pick), ["Bot inventory full"])
        self.assertIn("At most 2 actions per shop bot per tick", self.act(*[{"bot": 0, "action": "wait"}] * 3))

    def test_only_the_right_truck_takes_the_items(self):
        order = next(iter(self.state["orders"].values()))
        self.act({"type": "claim", "truck": "t1", "order": order["id"]})
        self.place(0, (7, 1), order["items_required"][:1])
        self.act({"bot": 0, "action": "load"})
        self.assertEqual(self.state["orders"][order["id"]]["items_delivered"], [])
        self.place(0, (2, 1), order["items_required"][:1])
        self.act({"bot": 0, "action": "load"})
        self.assertEqual(self.state["orders"][order["id"]]["items_delivered"], order["items_required"][:1])


if __name__ == "__main__":
    unittest.main()
