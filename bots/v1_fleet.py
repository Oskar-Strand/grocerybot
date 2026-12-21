"""Grocery Bot v2 AI: runs the whole fleet (every truck and every shop robot).

  grocerybot benchmark --seeds 1-5 --compare before

Input/output: one JSON object per line on stdin/stdout. Diagnostics go to stderr.
Standard library only.

How it plays, each tick:
  1. Trucks (Fleet): a truck that is docked and empty, or nearly home, claims a batch of
     open orders. Batches maximise expected points per tick, counting picking time,
     driving time, lateness and the end of the match. A truck leaves when its whole
     queue is loaded, with the stop order that earns the most.
  2. Robots (Shop): the items every truck still needs are split into trips of up to
     three nearby shelves, and each trip goes to the closest free robot. Robots pick for
     a returning truck too, and wait at its bay.
  3. Movement: robots step in priority order and push lower-priority robots out of the
     way, so they do not deadlock in the aisles.

Not done yet: `route` is never sent, so trucks drive the server's default path (shortest
in metres, ignoring speed limits and traffic). Travel estimates assume that same path.
"""
from collections import Counter, deque
from itertools import permutations
import heapq
import json
import math
import sys
import time

MOVES = {"move_up": (0, -1), "move_down": (0, 1), "move_left": (-1, 0), "move_right": (1, 0)}
TRUCK_FACTOR = 1.15    # a loaded truck is slower than a car (BOT_PROTOCOL.md, "Routes")
TRUCK_MAX_KMH = 80
FAR = 10 ** 6

# Tuning knobs, in ticks unless noted.
DRIVE_SLACK = 1.15     # real driving time / free-flow time (traffic, lights, crossings)
PREP_BASE = 10         # picking and loading time for a batch: base + per item
PREP_PER_ITEM = 0.5
CLAIM_AHEAD = 20       # a returning truck claims when it is this close to home
END_MARGIN = 6         # do not plan deliveries closer than this to the end
POOL = 24              # most promising open orders considered for a batch
SEEDS = 8              # how many of those a batch may be built around
THINK_SECONDS = 0.35   # start no new batch or map search after this long in one tick


class Roads:
    """Driving times along the server's default paths."""

    def __init__(self, data, tick_seconds):
        calibration = data.get("town", {}).get("calibration", {}).get("car_calibration", 1.28)
        self.tick_seconds = tick_seconds
        self.adj, self.seconds = {}, {}
        for a, b, metres, limit, *_ in data["edges"]:
            speed = min(limit, TRUCK_MAX_KMH) / 3.6 / (calibration * TRUCK_FACTOR)
            self.adj.setdefault(a, []).append((b, metres, metres / speed))
            self.seconds[(a, b)] = metres / speed
        self.trees = {}
        self.position = {node: (lat, lon) for node, lat, lon in data["nodes"]}
        self.stop_at = math.inf  # wall-clock time after which no new map search starts

    def ticks(self, start, goal):
        """Expected ticks from start to goal."""
        if start not in self.trees:
            if time.perf_counter() > self.stop_at:
                return self._guess(start, goal)
            self.trees[start] = self._tree(start)
        return self.trees[start].get(goal, FAR) * DRIVE_SLACK / self.tick_seconds

    def _guess(self, start, goal):
        """Rough ticks from the straight line: 1.4 x the distance at 25 km/h."""
        (lat, lon), (lat2, lon2) = self.position[start], self.position[goal]
        metres = 111_000 * math.hypot(lat2 - lat, (lon2 - lon) * math.cos(math.radians(lat)))
        return metres * 1.4 / (25 / 3.6) / self.tick_seconds

    def path_ticks(self, path):
        return sum(self.seconds.get(edge, 0) for edge in zip(path, path[1:])) * DRIVE_SLACK / self.tick_seconds

    def _tree(self, start):
        metres_to, seconds_to, queue = {start: 0.0}, {start: 0.0}, [(0.0, start)]
        while queue:
            metres, node = heapq.heappop(queue)
            if metres != metres_to[node]:
                continue
            for b, length, seconds in self.adj.get(node, ()):
                if metres + length < metres_to.get(b, FAR):
                    metres_to[b] = metres + length
                    seconds_to[b] = seconds_to[node] + seconds
                    heapq.heappush(queue, (metres + length, b))
        return seconds_to


class Fleet:
    """Claims orders and dispatches trucks."""

    def __init__(self, start):
        self.rules = start["rules"]
        self.end = start["ticks"]
        self.home = start["home"]
        self.roads = Roads(start["map"], self.rules["tick_seconds"])
        self.stop_ticks = self.rules["delivery_seconds"] / self.rules["tick_seconds"]
        self.batch_size = min(self.rules["truck_capacity"], self.rules["max_claims_per_truck"])

    def deadline(self, order):
        """The deadline tick; for an open order, the one it gets when we claim it."""
        if order["deadline_tick"] is not None:
            return order["deadline_tick"]
        rules = self.rules
        drive = math.ceil(order["drive_metres"] / (rules["allowance_kmh"] / 3.6) / rules["tick_seconds"])
        return (order["released_tick"] + rules["accept_grace_ticks"] + rules["prep_base_ticks"]
                + rules["prep_ticks_per_item"] * len(order["items_required"]) + drive)

    def points(self, order, arrival):
        if arrival > self.end - END_MARGIN:
            return -self.rules["undelivered_penalty"]
        steps = max(0, arrival - self.deadline(order)) // self.rules["late_step_ticks"]
        points = order["reward"] * max(0, 100 - steps * self.rules["late_step_percent"]) / 100
        clock = self.rules["clock_start"] + (self.rules["day_end"] - self.rules["clock_start"]) * arrival / self.end
        if any(a <= clock < b for a, b in self.rules["rush_hours"]):
            points *= 1 + self.rules["rush_bonus_percent"] / 100
        return points

    def trip(self, stops, depart):
        """(expected points, tick the truck is home again) for stops in this order."""
        at, tick, total = self.home, depart, 0
        for order in stops:
            tick += self.roads.ticks(at, order["node"])
            total += self.points(order, tick)
            tick += self.stop_ticks
            at = order["node"]
        return total, tick + self.roads.ticks(at, self.home)

    def best_order(self, orders, depart):
        def value(stops):
            points, back = self.trip(stops, depart)
            return points - back  # points first; a shorter trip breaks near-ties
        return max(permutations(orders), key=value)

    def home_in(self, truck, tick):
        """Ticks until the truck is docked, or None while it still has deliveries."""
        if truck["status"] == "docked":
            return 0
        if not truck["returning"]:
            return None
        if truck["route"]:
            return self.roads.path_ticks(truck["route"]) + 1
        return self.roads.ticks(truck["node"], self.home) + 1

    def batch(self, orders, tick, home_in):
        """The set of orders with the most expected points per tick of truck time."""
        def rate(stops):
            items = sum(len(o["items_required"]) for o in stops)
            depart = tick + max(home_in, PREP_BASE + PREP_PER_ITEM * items)
            points, back = self.trip(stops, depart)
            return points / (back - tick - home_in + 1)

        def solo(order):  # one order alone; the drive home is taken to equal the drive out
            drive = self.roads.ticks(self.home, order["node"])
            depart = tick + max(home_in, PREP_BASE + PREP_PER_ITEM * len(order["items_required"]))
            return self.points(order, depart + drive) / (depart + 2 * drive - tick - home_in + 1)

        orders = sorted(orders, key=solo, reverse=True)[:POOL]
        best, best_rate = [], 0
        for seed in orders[:SEEDS]:
            stops, current = [seed], rate([seed])
            while len(stops) < self.batch_size:
                options = [stops[:i] + [o] + stops[i:] for o in orders if o not in stops for i in range(len(stops) + 1)]
                if not options:
                    break
                candidate = max(options, key=rate)
                candidate_rate = rate(candidate)
                if candidate_rate <= current:
                    break
                stops, current = candidate, candidate_rate
            if current > best_rate:
                best, best_rate = stops, current
        return best

    def actions(self, trucks, orders, tick):
        actions, leaving = [], set()
        self.roads.ticks(self.home, self.home)  # the map search from home is always needed
        self.roads.stop_at = time.perf_counter() + THINK_SECONDS
        available = [o for o in orders.values() if o["status"] == "open"]
        waiting = []
        for truck in trucks:
            queue = [orders[o] for o in truck["queue"] if o in orders]
            if truck["status"] == "docked" and queue:
                if all(o["ready_at_tick"] is not None and o["ready_at_tick"] <= tick for o in queue):
                    stops = self.best_order(queue[:self.batch_size], tick)
                    actions.append({"type": "dispatch", "truck": truck["id"], "stops": [o["id"] for o in stops]})
                    leaving.add(truck["id"])
            elif not queue:
                home_in = self.home_in(truck, tick)
                if home_in is not None and home_in <= CLAIM_AHEAD:
                    waiting.append((home_in, truck["id"]))
        for home_in, truck_id in sorted(waiting):
            if time.perf_counter() > self.roads.stop_at:
                break  # the other trucks claim next tick
            chosen = self.batch(available, tick, home_in)
            for order in chosen:
                actions.append({"type": "claim", "truck": truck_id, "order": order["id"]})
                available.remove(order)
        return actions, leaving


class Shop:
    """Picks, carries and loads with every robot."""

    def __init__(self, start):
        shop = start["shop"]
        self.width, self.height = shop["grid"]["width"], shop["grid"]["height"]
        self.turns = start["rules"].get("bot_actions_per_tick", 1)
        self.capacity = start["rules"]["bot_capacity"]
        self.spawn = tuple(shop["spawn"])
        blocked = {tuple(c) for c in shop["grid"]["walls"]} | {tuple(i["position"]) for i in shop["items"]}
        self.floor = {(x, y) for x in range(self.width) for y in range(self.height)} - blocked
        self.next_to = {c: [(name, (c[0] + dx, c[1] + dy)) for name, (dx, dy) in MOVES.items()
                            if (c[0] + dx, c[1] + dy) in self.floor] for c in self.floor}
        # Walking distance from every cell to: each product, each truck's bay, the parking rows.
        self.shelf_at, beside, self.shelf_x = {}, {}, {}
        for item in shop["items"]:
            x, y = item["position"]
            self.shelf_x.setdefault(item["type"], (x, y))
            for dx, dy in MOVES.values():
                cell = (x + dx, y + dy)
                if cell in self.floor:
                    beside.setdefault(item["type"], set()).add(cell)
                    self.shelf_at[(cell, item["type"])] = item["id"]
        self.to_item = {kind: self._distances(cells) for kind, cells in beside.items()}
        self.beside = beside
        self.to_bay = {b["truck"]: self._distances({tuple(c) for c in b["load_cells"]}) for b in shop["bays"]}
        self.to_parking = self._distances({c for c in self.floor if c[1] >= self.height - 3})
        self.jobs = {}     # robot id -> {"truck": truck id, "picks": [product, ...]}
        self.stuck = Counter()

    def _distances(self, goals):
        goals = {g for g in goals if g in self.floor}
        distance, queue = {g: 0 for g in goals}, deque(goals)
        while queue:
            cell = queue.popleft()
            for _, other in self.next_to[cell]:
                if other not in distance:
                    distance[other] = distance[cell] + 1
                    queue.append(other)
        return distance

    def _walk(self, cell, picks, truck):
        """Approximate steps to visit the shelves in this order and reach the bay."""
        steps = 0
        for kind in picks:
            steps += self.to_item[kind].get(cell, FAR)
            cell = min(self.beside[kind], key=lambda c: self.to_item[kind][c] + abs(c[0] - cell[0]) + abs(c[1] - cell[1]))
        return steps + self.to_bay[truck].get(cell, FAR)

    def assign(self, bots, trucks, orders):
        """Give free robots the items that no other robot is already fetching."""
        for bot in bots:
            job = self.jobs.get(bot["id"])
            if job and not job["picks"] and not bot["inventory"]:
                del self.jobs[bot["id"]]
        free = {b["id"]: b for b in bots if b["id"] not in self.jobs}
        for truck in trucks:  # most urgent first
            need = Counter()
            for order_id in truck["queue"]:
                if order_id in orders:
                    need += Counter(orders[order_id]["items_required"]) - Counter(orders[order_id]["items_delivered"])
            for bot in bots:
                job = self.jobs.get(bot["id"])
                if job and job["truck"] == truck["id"]:
                    need -= Counter(bot["inventory"]) + Counter(job["picks"])
            for bot in list(free.values()):  # leftovers in a free robot's hands
                useful = Counter(bot["inventory"]) & need
                if useful:
                    need -= useful
                    self.jobs[bot["id"]] = {"truck": truck["id"], "picks": []}
                    del free[bot["id"]]
            items = sorted(need.elements(), key=lambda kind: self.shelf_x[kind])
            for i in range(0, len(items), self.capacity):
                hands = [b for b in free.values() if not b["inventory"]]
                if not hands:
                    return
                orderings = set(permutations(items[i:i + self.capacity]))
                _, bot_id, picks = min((self._walk(tuple(b["position"]), p, truck["id"]), b["id"], p) for b in hands for p in orderings)
                self.jobs[bot_id] = {"truck": truck["id"], "picks": list(picks)}
                del free[bot_id]

    def actions(self, bots, trucks, orders, leaving):
        self.assign(bots, trucks, orders)
        docked = {t["id"] for t in trucks if t["status"] == "docked"} - leaving
        position = {b["id"]: tuple(b["position"]) for b in bots}
        inventory = {b["id"]: list(b["inventory"]) for b in bots}
        actions = []
        self.status = {}
        for _ in range(self.turns):
            goals, busy = {}, {}
            for bot in position:
                job, cell = self.jobs.get(bot), position[bot]
                if job is None:
                    goals[bot] = self.to_parking
                elif job["picks"]:
                    here = next((k for k in job["picks"] if (cell, k) in self.shelf_at), None)
                    if here is not None:
                        busy[bot] = {"bot": bot, "action": "pick_up", "item_id": self.shelf_at[(cell, here)]}
                        job["picks"].remove(here)
                        inventory[bot].append(here)
                    else:
                        goals[bot] = self.to_item[job["picks"][0]]
                elif self.to_bay[job["truck"]].get(cell) == 0 and job["truck"] in docked and inventory[bot]:
                    busy[bot] = {"bot": bot, "action": "load", "truck": job["truck"]}
                    inventory[bot] = []
                    del self.jobs[bot]
                else:
                    goals[bot] = self.to_bay[job["truck"]]
            moves = self._step(position, goals, busy)
            for bot in position:
                if bot in busy or bot in moves:
                    self.status[bot] = "work"
                elif self.status.get(bot) != "work":
                    job = self.jobs.get(bot)
                    at_goal = goals[bot].get(position[bot]) == 0
                    self.status[bot] = "idle" if job is None else "truck" if at_goal else "blocked"
            for bot in sorted(position):
                if bot in busy:
                    actions.append(busy[bot])
                elif bot in moves:
                    name, position[bot] = moves[bot]
                    actions.append({"bot": bot, "action": name})
                else:
                    # Keeps this robot's later action in the same round as everyone else's.
                    actions.append({"bot": bot, "action": "wait"})
        return actions

    def _step(self, position, goals, busy):
        """One move per robot. The server moves robots in ID order, so a robot can only enter
        a cell that is empty, or that a lower-numbered robot leaves in the same round."""
        at = {}
        for bot, cell in position.items():
            if cell != self.spawn:  # robots may stack on the spawn cell
                at[cell] = bot
        taken = {position[bot] for bot in busy if position[bot] != self.spawn}
        moves, decided = {}, set(busy)

        def place(bot, pushed_from=None):
            decided.add(bot)
            cell, distance = position[bot], goals[bot]
            options = [(distance.get(cell, FAR), 1 if pushed_from else 0, "wait", cell)]
            options += [(distance.get(c, FAR), 0.5 if c not in at else 0.8, name, c) for name, c in self.next_to[cell]]
            for _, _, name, target in sorted(options):
                if target in taken or target == pushed_from:
                    continue
                if target == cell:
                    break
                other = at.get(target)
                if other is not None:
                    if other in decided:
                        if other not in moves or other > bot:
                            continue
                    else:
                        if target != self.spawn:
                            taken.add(target)
                        moved = place(other, cell)
                        if not moved or other > bot:
                            # It stays, or it only leaves after our turn: wait for it here.
                            if not moved:
                                taken.add(target)
                                continue
                            taken.discard(target)
                            break
                if target != self.spawn:
                    taken.add(target)
                moves[bot] = (name, target)
                return True
            if cell != self.spawn:
                taken.add(cell)
            return False

        def priority(bot):
            job = self.jobs.get(bot)
            return (job is None, -self.stuck[bot], bool(job and job["picks"]), bot)

        for bot in sorted(goals, key=priority):
            if bot not in decided:
                place(bot)
        for bot in goals:
            waiting = bot not in moves and goals[bot].get(position[bot], 0) > 0
            self.stuck[bot] = self.stuck[bot] + 1 if waiting else 0
        return moves


class Bot:
    def __init__(self, start):
        self.me = start["you"]
        self.fleet = Fleet(start)
        self.shop = Shop(start)

    def actions(self, state):
        orders = {o["id"]: o for o in state["orders"]}
        trucks = [t for t in state["trucks"] if t["owner"] == self.me]
        actions, leaving = self.fleet.actions(trucks, orders, state["tick"])
        homes = {t["id"]: self.fleet.home_in(t, state["tick"]) for t in trucks}
        trucks.sort(key=lambda t: FAR if homes[t["id"]] is None else homes[t["id"]])
        return actions + self.shop.actions(state["bots"], trucks, orders, leaving)

    def robot_status(self):
        """What each robot did last tick: work, idle, truck (waits at a bay) or blocked."""
        return self.shop.status


def main():
    bot = None
    greeted = False
    for line in sys.stdin:
        message = json.loads(line)
        if message.get("type") == "match_start":
            bot = Bot(message)
        elif message.get("type") == "state" and bot is not None:
            reply = {"tick": message["tick"], "actions": bot.actions(message)}
            if message.get("chat_open") and not greeted:
                reply["chat"] = "Good luck, fleets!"
                greeted = True
            print(json.dumps(reply), flush=True)
        elif message.get("type") == "game_over":
            break


if __name__ == "__main__":
    main()
