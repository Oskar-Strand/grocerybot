"""Grocery Bot v2 AI (v6): runs the whole fleet (every truck and every shop robot).

  ./ranked.sh                          ranked with match log (play_logged.py)
  python3 benchmark.py --bot ai.py ...

Input/output: one JSON object per line on stdin/stdout. Diagnostics go to stderr.
Standard library only.

How it plays, each tick:
  1. Trucks (Fleet, new in v6): every truck that may claim (docked or returning, with room) is
     planned together. A truck's plan is worth its expected points minus LAMBDA points per tick
     of truck time until it is home again (plus TRIP_COST for loading). Greedily, over the whole
     board, the order that raises some plan the most goes to that truck at its best place in the
     route: extra driving time on the roads, delay and lateness for the orders it already holds,
     and the end of the match all count. New orders are weighed the tick they appear.
     An empty truck that is docked or less than AHEAD ticks from home always takes the best order
     it can still deliver (no threshold), so robots pick before it docks.
     A loaded truck tops up while it waits, and leaves when it is full or when no order is worth
     adding, with the stop order that earns the most.
  2. Robots (Shop, as v4): the items every truck still needs are split into trips of up to
     three nearby shelves, and each trip goes to the closest free robot. Robots start picking
     for a returning truck JIT ticks before it docks, and wait at its bay.
  3. Movement: robots step in priority order and push lower-priority robots out of the
     way, so they do not deadlock in the aisles.
  4. Routes: every truck gets the fastest path to its next stop or home, counting speed
     limits, traffic, rush hour, closures, lights and crossings. Paths are planned again
     when the target, the traffic or the closures change.

Versions: v4 is bots/frozen_v4.py (GB_BOT=v4 in play_logged.py); v6 is also kept as bots/v6.py.
"""
from collections import Counter, deque
from itertools import permutations
import hashlib
import heapq
import json
import math
import os
import sys
import time
import traceback

MOVES = {"move_up": (0, -1), "move_down": (0, 1), "move_left": (-1, 0), "move_right": (1, 0)}
TRUCK_FACTOR = 1.15    # a loaded truck is slower than a car (BOT_PROTOCOL.md, "Routes")
TRUCK_MAX_KMH = 80
FAR = 10 ** 6

# Tuning knobs, in ticks unless noted.
DRIVE_SLACK = float(os.environ.get("GB_DRIVE_SLACK", "1.2"))      # real driving time / free-flow time (traffic, lights, crossings)
PREP_BASE = 10         # picking and loading time for an order: base + per item
PREP_PER_ITEM = 0.5
END_MARGIN = 6         # do not plan deliveries closer than this to the end
TRIP_COST = float(os.environ.get("GB_TRIP_COST", "10"))         # ticks a stop at the shop really costs (loading, queue at the bay)
JIT = float(os.environ.get("GB_JIT", "14"))   # v4: start picking for a truck only when it is this many ticks from docking
LAMBDA = float(os.environ.get("GB_V6_LAMBDA", "6"))   # points one tick of truck time is worth: a price, not a threshold
POOL = int(os.environ.get("GB_V6_POOL", "30"))         # most promising open orders weighed each tick
AHEAD = float(os.environ.get("GB_V6_AHEAD", "20"))     # an empty returning truck this close to home also always takes the best order
THINK_SECONDS = 0.35   # start no new map search after this long in one tick
# Benchmarks set GB_DETERMINISTIC=1: the per-tick limit counts work (new map searches, new routes) instead of
# wall-clock seconds, so the same bot on the same seed always plays the same match, whatever the machine is doing.
DETERMINISTIC = os.environ.get("GB_DETERMINISTIC", "0") == "1"
TREE_BUDGET = int(os.environ.get("GB_V6_TREES", "24"))        # new map searches per tick
ROUTE_BUDGET = int(os.environ.get("GB_ROUTE_BUDGET", "10"))   # new truck routes per tick


_TREES = {}  # free-flow search trees shared by every bot in this process that plays the same map (they are identical)


class Roads:
    """Expected driving times, and the fastest route right now."""

    def __init__(self, data, tick_seconds):
        calibration = data.get("town", {}).get("calibration", {}).get("car_calibration", 1.28)
        self.tick_seconds = tick_seconds
        edges = data["edges"]
        self.trees = _TREES.setdefault((len(edges), tuple(edges[0]), tuple(edges[len(edges) // 2]), tuple(edges[-1]), calibration), {})
        self.adj, self.seconds = {}, {}
        for a, b, metres, limit, *_ in data["edges"]:
            speed = min(limit, TRUCK_MAX_KMH) / 3.6 / (calibration * TRUCK_FACTOR)
            self.adj.setdefault(a, []).append((b, metres / speed))
            self.seconds[(a, b)] = metres / speed
        # Red lights and busy crossings follow fixed cycles, shifted per node (engine/network.py).
        def shift(node):
            return int.from_bytes(hashlib.sha256(str(node).encode()).digest()[:8], "big")
        self.signals = {n: shift(n) % 60 for n in data.get("signals", [])}
        self.crossings = {n: shift(n) % 50 for n in data.get("crossings", [])}
        self.stop_signs = set(data.get("stops", []))
        self.waits = set(self.signals) | set(self.crossings) | self.stop_signs
        self.slow, self.closed = {}, set()  # this tick's traffic and closures
        self.position = {node: (lat, lon) for node, lat, lon in data["nodes"]}
        self.stop_at = math.inf  # wall-clock time after which no new map search starts
        self.known, self.built, self.routed_now = set(), 0, 0  # deterministic mode: searches this bot has asked for, and this tick's work

    def ticks(self, start, goal):
        """Expected ticks from start to goal."""
        if DETERMINISTIC:
            if start not in self.known:  # what exists in the shared cache must not change what this bot does
                if self.built >= TREE_BUDGET:
                    return self._guess(start, goal)
                self.built += 1
                self.known.add(start)
            tree = self.trees.get(start)
            if tree is None:
                tree = self.trees[start] = self._tree(start)
        else:
            tree = self.trees.get(start)
            if tree is None:
                if time.perf_counter() > self.stop_at:
                    return self._guess(start, goal)
                tree = self.trees[start] = self._tree(start)
        return tree.get(goal, FAR) * DRIVE_SLACK / self.tick_seconds

    def out_of_time(self):
        """True when this tick's search budget is used up."""
        return self.built >= TREE_BUDGET if DETERMINISTIC else time.perf_counter() > self.stop_at

    def out_of_routes(self):
        return self.routed_now >= ROUTE_BUDGET if DETERMINISTIC else time.perf_counter() > self.stop_at

    def _guess(self, start, goal):
        """Rough ticks from the straight line: 1.4 x the distance at 25 km/h."""
        (lat, lon), (lat2, lon2) = self.position[start], self.position[goal]
        metres = 111_000 * math.hypot(lat2 - lat, (lon2 - lon) * math.cos(math.radians(lat)))
        return metres * 1.4 / (25 / 3.6) / self.tick_seconds

    def path_ticks(self, path):
        return sum(self.seconds.get(edge, 0) for edge in zip(path, path[1:])) * DRIVE_SLACK / self.tick_seconds

    def wait(self, node, now):
        """Seconds a truck waits at a node when it gets there at game second `now`."""
        if node in self.signals:
            phase = (now + self.signals[node]) % 60
            if phase >= 32:
                return 60 - phase
        if node in self.crossings:
            phase = (now + self.crossings[node]) % 50
            if phase < 7:
                return 7 - phase
        return 2 if node in self.stop_signs else 0

    def edge_seconds(self, a, b):
        return self.seconds[(a, b)] / self.slow.get((a, b), 1)

    def fastest(self, start, goal, now):
        """The fastest open path from start at game second `now`, or None."""
        cost_to, previous, queue = {start: now}, {}, [(now, start)]
        while queue:
            cost, node = heapq.heappop(queue)
            if cost != cost_to[node]:
                continue
            if node == goal:
                path = [goal]
                while path[-1] != start:
                    path.append(previous[path[-1]])
                return path[::-1]
            if node in self.waits:
                cost += self.wait(node, cost)
            for b, seconds in self.adj.get(node, ()):
                drive = seconds / self.slow.get((node, b), 1)
                arrival = cost + drive
                if arrival < cost_to.get(b, math.inf) and (node, b) not in self.closed:
                    cost_to[b], previous[b] = arrival, node
                    heapq.heappush(queue, (arrival, b))
        return None

    def _tree(self, start):
        """Free-flow seconds from start to every node on the fastest paths."""
        seconds_to, queue = {start: 0.0}, [(0.0, start)]
        while queue:
            cost, node = heapq.heappop(queue)
            if cost != seconds_to[node]:
                continue
            for b, seconds in self.adj.get(node, ()):
                if cost + seconds < seconds_to.get(b, math.inf):
                    seconds_to[b] = cost + seconds
                    heapq.heappush(queue, (cost + seconds, b))
        return seconds_to


class Fleet:
    """Claims orders and dispatches trucks."""

    def __init__(self, start):
        self.rules = start["rules"]
        self.end = start["ticks"]
        self.home = start["home"]
        self.roads = Roads(start["map"], self.rules["tick_seconds"])
        self.stop_ticks = self.rules["delivery_seconds"] / self.rules["tick_seconds"]
        self.routed = {}         # truck id -> (target node, traffic version) of its last route
        self.traffic = None      # the raw traffic and closures behind the current version
        self.version = 0
        self.batch_size = min(self.rules["truck_capacity"], self.rules["max_claims_per_truck"])
        self.stats = Counter()   # how often each decision was taken
        self.claimed_at = {}     # order id -> tick we claimed it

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

    # Driving times: the tree from a, else the tree from b read backwards, else the normal lookup (builds a tree or guesses).
    def leg(self, a, b):
        roads = self.roads
        if a == b:
            return 0.0
        mine = roads.known if DETERMINISTIC else roads.trees
        if a in mine:
            return roads.ticks(a, b)
        if b in mine:
            return roads.ticks(b, a)
        return roads.ticks(a, b)

    def trip(self, stops, depart):
        at, tick, total = self.home, depart, 0
        for order in stops:
            tick += self.leg(at, order["node"])
            total += self.points(order, tick)
            tick += self.stop_ticks
            at = order["node"]
        return total, tick + self.leg(at, self.home)

    def value(self, seq, depart, tick):
        if not seq:
            return 0.0
        points, back = self.trip(seq, depart)
        return points - LAMBDA * (back - tick + TRIP_COST)

    def ready(self, order, tick, home_in):
        """Estimated tick this order is loaded."""
        if order.get("ready_at_tick") is not None:
            return order["ready_at_tick"]
        start = self.claimed_at.get(order["id"], tick)
        if home_in > JIT:            # robots start picking for a returning truck JIT ticks before it docks
            start = max(start, tick + home_in - JIT)
        return max(tick + 1, start + PREP_BASE + PREP_PER_ITEM * len(order["items_required"]))

    def best_insert(self, plan, order, tick):
        """(gain, new sequence, new departure) for adding order to plan at its best place."""
        depart = max(plan["depart"], self.ready(order, tick, plan["home_in"]))
        seq, best = plan["seq"], None
        for i in range(len(seq) + 1):
            new = seq[:i] + [order] + seq[i:]
            v = self.value(new, depart, tick)
            if best is None or v > best[0]:
                best = (v, new)
        return best[0] - plan["value"], best[1], depart

    def actions(self, trucks, orders, tick):
        actions, leaving = [], set()
        roads = self.roads
        roads.ticks(self.home, self.home)
        roads.stop_at = time.perf_counter() + THINK_SECONDS
        roads.built = roads.routed_now = 0
        available = [o for o in orders.values() if o["status"] == "open"]

        # Most promising orders first (one order alone from home), and search trees from their addresses.
        def solo(order):
            drive = self.leg(self.home, order["node"])
            return self.points(order, tick + PREP_BASE + drive) - LAMBDA * (2 * drive + PREP_BASE + TRIP_COST)
        pool = [o for o in sorted(available, key=solo, reverse=True)[:POOL] if self.points(o, tick + PREP_BASE + self.leg(self.home, o["node"])) > 0]
        for order in pool:
            if roads.out_of_time():
                break
            roads.ticks(order["node"], order["node"])

        plans, loaded = {}, {}
        for truck in trucks:
            home_in = self.home_in(truck, tick)
            if home_in is None:
                continue
            queue = [orders[o] for o in truck["queue"] if o in orders]
            room = self.batch_size - len(truck["queue"]) - len(truck.get("cargo", ()))
            docked = truck["status"] == "docked"
            if docked and queue and all(o["ready_at_tick"] is not None and o["ready_at_tick"] <= tick for o in queue):
                loaded[truck["id"]] = queue
            if room <= 0:
                continue
            depart = max([tick + home_in] + [self.ready(o, tick, home_in) for o in queue])
            seq = list(self.best_order(queue, depart)) if queue else []
            plans[truck["id"]] = {"seq": seq, "depart": depart, "home_in": home_in, "room": room, "docked": docked,
                                  "value": self.value(seq, depart, tick), "new": []}

        # Greedy over every (truck, order) pair; only the plan that changed is evaluated again.
        gains = {(t, o["id"]): self.best_insert(p, o, tick) for t, p in plans.items() for o in pool}
        taken = set()
        while gains:
            (t, oid), (gain, seq, depart) = max(gains.items(), key=lambda kv: kv[1][0])
            if gain <= 0:
                break
            self._take(plans[t], t, oid, seq, depart, tick, taken, actions)
            gains = {k: v for k, v in gains.items() if k[1] != oid and plans[k[0]]["room"] > 0}
            for o in pool:
                if (t, o["id"]) in gains:
                    gains[(t, o["id"])] = self.best_insert(plans[t], o, tick)
        # An empty truck that is docked, or less than AHEAD ticks from home, always takes the best order there is (nearest home first).
        for t, plan in sorted(plans.items(), key=lambda kv: kv[1]["home_in"]):
            if not plan["seq"] and (plan["docked"] or plan["home_in"] <= AHEAD):
                options = [(self.best_insert(plan, o, tick), o["id"]) for o in pool if o["id"] not in taken]
                if options:
                    (gain, seq, depart), oid = max(options, key=lambda x: x[0][0])
                    self._take(plan, t, oid, seq, depart, tick, taken, actions)
                    self.stats["v6_forced"] += 1
        # A loaded truck leaves when it is full or when nothing was worth adding this tick.
        for t, queue in loaded.items():
            plan = plans.get(t)
            if plan is None or not plan["new"]:
                stops = self.best_order(queue[:self.batch_size], tick)
                actions.append({"type": "dispatch", "truck": t, "stops": [o["id"] for o in stops]})
                leaving.add(t)
                self.stats["v6_full" if plan is None else "v6_left"] += 1
        self.sent = sum(a["type"] == "claim" for a in actions)
        return actions, leaving

    def _take(self, plan, truck_id, order_id, seq, depart, tick, taken, actions):
        plan.update(seq=seq, depart=depart, value=self.value(seq, depart, tick), room=plan["room"] - 1)
        plan["new"].append(order_id)
        taken.add(order_id)
        self.claimed_at[order_id] = tick
        actions.append({"type": "claim", "truck": truck_id, "order": order_id})
        self.stats["v6_claims"] += 1


    def routes(self, state, trucks, dispatched):
        """`route` actions for trucks whose target, traffic or closures changed."""
        closed = [event["edges"] for event in state["events"]]
        traffic = (state["traffic"]["slow_edges"], closed)
        if traffic != self.traffic:
            self.traffic, self.version = traffic, self.version + 1
            self.roads.slow = {(a, b): factor for a, b, factor in traffic[0]}
            self.roads.closed = {tuple(edge) for edges in closed for edge in edges}
        orders = {o["id"]: o for o in state["orders"]}
        actions = []
        for truck in trucks:
            stops = dispatched.get(truck["id"], truck["stops"])
            if truck["status"] == "docked" and truck["id"] not in dispatched:
                self.routed.pop(truck["id"], None)
                continue
            target = orders[stops[0]]["node"] if stops and not truck["returning"] else self.home
            wanted = (target, self.version)
            if self.routed.get(truck["id"]) == wanted:
                continue
            if self.roads.out_of_routes():
                break  # the rest are planned next tick
            node, now = truck["node"], state["tick"] * self.rules["tick_seconds"]
            if truck["edge"]:
                node = truck["edge"][1]
                now += self.roads.edge_seconds(*truck["edge"]) * (1 - truck["progress"])
            path = self.roads.fastest(node, target, now)
            self.roads.routed_now += 1
            if path:
                actions.append({"type": "route", "truck": truck["id"], "path": path})
                self.routed[truck["id"]] = wanted
        return actions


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
        self.homes = {}                           # truck id -> ticks until it is docked (set by Bot each tick)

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
            away = self.homes.get(truck["id"])
            if JIT and away is not None and away > JIT:
                continue  # too early to start picking for this truck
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
        """Never raises: after an error every robot waits this tick, and the error goes to stderr."""
        try:
            return self._actions(state)
        except Exception:
            self.errors = getattr(self, "errors", 0) + 1
            if self.errors <= 5:
                print(f"tick {state.get('tick')}: {traceback.format_exc()}", file=sys.stderr, flush=True)
            return [{"bot": b["id"], "action": "wait"} for b in state.get("bots", [])]

    def _actions(self, state):
        orders = {o["id"]: o for o in state["orders"]}
        trucks = [t for t in state["trucks"] if t["owner"] == self.me]
        actions, leaving = self.fleet.actions(trucks, orders, state["tick"])
        dispatched = {a["truck"]: a["stops"] for a in actions if a["type"] == "dispatch"}
        actions += self.fleet.routes(state, trucks, dispatched)
        homes = {t["id"]: self.fleet.home_in(t, state["tick"]) for t in trucks}
        trucks.sort(key=lambda t: FAR if homes[t["id"]] is None else homes[t["id"]])
        self.shop.homes = homes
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
