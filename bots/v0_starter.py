"""Grocery Bot v2 starter AI: plays a full match, and plays it badly on purpose.

Run it with the grocerybot command (install: curl -fsSL https://grocerybot.no/install.sh | sh).
In a folder made by `grocerybot init`, grocerybot.toml already points at this file:
  grocerybot play --url "<URL from Connect your AI in the room>"
  grocerybot practice --difficulty medium --seed 7
  grocerybot benchmark --seeds 1-5
Anywhere else, name it after --, e.g. `grocerybot practice -- python3 starter_ai.py`.
(In the Grocery Bot repository, `python3 -m gameserver.cli` works the same as `grocerybot`.)

Input/output: one JSON object per line on stdin/stdout. Print diagnostics to stderr.
Standard library only, so you can copy this file and start improving it.

What it does (the same on every difficulty, so its score barely grows with the fleet):
  1. Uses ONE truck (t1) and ONE shop robot (robot 0). The rest of the fleet idles.
  2. Claims the NEWEST open order (its delivery clock started last), ignoring distance
     and reward.
  3. Sends the truck with exactly ONE order as soon as it is loaded.
  4. Never sends a `route`, so the server drives its default path: the shortest in
     metres, ignoring speed limits, traffic, rush hour and traffic lights. The same
     slow default takes the truck back to the shop.
  5. Robot 0 walks to the nearest shelf of the first missing product, one shelf at a
     time, and only loads when it carries everything still missing (or is full). A
     robot may act twice per tick: it picks one action, imagines its result, then
     picks the second.

Room for improvement, roughly in order of payoff: use every truck and robot; batch
nearby orders (up to five per truck) with a good stop order; claim by value per minute
and deadline; send fast routes (speed limits, traffic, closures, rush hour,
signals) for deliveries AND the trip home; claim new orders while returning; split
picking across robots and pre-pick; avoid orders you cannot deliver on time.
"""
from collections import deque
import json
import sys

MOVES = {"move_up": (0, -1), "move_down": (0, 1), "move_left": (-1, 0), "move_right": (1, 0)}
CAPACITY = 3


class StarterBot:
    def __init__(self, start):
        self.me = start["you"]
        shop = start["shop"]
        self.width, self.height = shop["grid"]["width"], shop["grid"]["height"]
        self.items = shop["items"]
        self.types = {i["id"]: i["type"] for i in self.items}
        self.turns = start["rules"].get("bot_actions_per_tick", 1)
        self.blocked = {tuple(c) for c in shop["grid"]["walls"]} | {tuple(i["position"]) for i in self.items}
        self.load_cells = {b["truck"]: [tuple(c) for c in b["load_cells"]] for b in shop["bays"]}

    def _path(self, start, goals):
        """Breadth-first search to the nearest goal cell; returns the first move or None."""
        start, goals = tuple(start), {tuple(g) for g in goals}
        if start in goals:
            return "here"
        queue, first = deque([start]), {start: None}
        while queue:
            x, y = queue.popleft()
            for name, (dx, dy) in MOVES.items():
                cell = (x + dx, y + dy)
                if cell in first or cell in self.blocked or not (0 <= cell[0] < self.width and 0 <= cell[1] < self.height):
                    continue
                first[cell] = first[(x, y)] or name
                if cell in goals:
                    return first[cell]
                queue.append(cell)
        return None

    def actions(self, state):
        if state["type"] != "state":
            return []
        orders = {o["id"]: o for o in state["orders"]}
        truck = next(t for t in state["trucks"] if t["owner"] == self.me and t["id"] == "t1")
        actions = []
        if truck["status"] == "docked":
            queued = [orders[o] for o in truck["queue"] if o in orders]
            if not queued:
                open_orders = sorted((o for o in orders.values() if o["status"] == "open"), key=lambda o: o["released_tick"], reverse=True)
                if open_orders:
                    actions.append({"type": "claim", "truck": "t1", "order": open_orders[0]["id"]})
            elif queued[0].get("ready_at_tick") is not None and queued[0]["ready_at_tick"] <= state["tick"]:
                actions.append({"type": "dispatch", "truck": "t1", "stops": [queued[0]["id"]]})
            else:
                actions.extend(self._robot_turns(state, queued[0]))
        return actions

    def _robot_turns(self, state, order):
        """Up to `bot_actions_per_tick` actions for robot 0, each planned from the result of the one before."""
        robot = {"position": list(state["bots"][0]["position"]), "inventory": list(state["bots"][0]["inventory"])}
        delivered = list(order["items_delivered"])
        actions = []
        for _ in range(self.turns):
            action = self._robot(robot, order["items_required"], delivered)
            if action is None:
                break
            actions.append(action)
            if action["action"] in MOVES:
                dx, dy = MOVES[action["action"]]
                robot["position"] = [robot["position"][0] + dx, robot["position"][1] + dy]
            elif action["action"] == "pick_up":
                robot["inventory"].append(self.types[action["item_id"]])
            else:
                for item in robot["inventory"][:]:
                    if delivered.count(item) < order["items_required"].count(item):
                        delivered.append(item)
                        robot["inventory"].remove(item)
        return actions

    def _robot(self, robot, required, delivered):
        missing = list(required)
        for item in delivered:
            missing.remove(item)
        carrying = list(robot["inventory"])
        still = list(missing)
        for item in carrying:
            if item in still:
                still.remove(item)
        if carrying and (not still or len(carrying) >= CAPACITY):
            move = self._path(robot["position"], self.load_cells["t1"])
            if move == "here":
                return {"bot": 0, "action": "load", "truck": "t1"}
            return {"bot": 0, "action": move} if move else None
        if not still:
            return None
        wanted = still[0]
        shelves = [i for i in self.items if i["type"] == wanted]
        for shelf in shelves:
            x, y = shelf["position"]
            if abs(robot["position"][0] - x) + abs(robot["position"][1] - y) == 1:
                return {"bot": 0, "action": "pick_up", "item_id": shelf["id"]}
        cells = [(i["position"][0] + dx, i["position"][1] + dy) for i in shelves for dx, dy in MOVES.values()]
        move = self._path(robot["position"], [c for c in cells if c not in self.blocked])
        return {"bot": 0, "action": move} if move and move != "here" else None

def main():
    policy = None
    greeted = False
    for line in sys.stdin:
        message = json.loads(line)
        if message.get("type") == "match_start":
            policy = StarterBot(message)
        elif message.get("type") == "state" and policy is not None:
            reply = {"tick": message["tick"], "actions": policy.actions(message)}
            # Optional --chat example. Ignore incoming chat and send one fixed greeting.
            if message.get("chat_open") and not greeted:
                reply["chat"] = "Good luck, fleets!"
                greeted = True
            print(json.dumps(reply), flush=True)
        elif message.get("type") == "game_over":
            break


if __name__ == "__main__":
    main()
