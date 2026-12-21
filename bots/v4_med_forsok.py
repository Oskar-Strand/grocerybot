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

  4. Routes: every truck gets the fastest path to its next stop or home, counting speed
     limits, traffic, rush hour, closures, lights and crossings. Paths are planned again
     when the target, the traffic or the closures change.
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
PREP_BASE = 10         # picking and loading time for a batch: base + per item
PREP_PER_ITEM = 0.5
CLAIM_AHEAD = float(os.environ.get("GB_CLAIM_AHEAD", "20"))       # a returning truck claims when it is this close to home
END_MARGIN = 6         # do not plan deliveries closer than this to the end
TRIP_COST = float(os.environ.get("GB_TRIP_COST", "10"))         # ticks a stop at the shop really costs (loading, queue at the bay); higher means fuller trucks
POOL = 24              # most promising open orders considered for a batch
SEEDS = 8              # how many of those a batch may be built around
# Strategy C: idle robots hold one of each popular product, so a new order loads at once.
PREPICK = os.environ.get("GB_PREPICK", "0") == "1"
SPEC_K = int(os.environ.get("GB_SPEC_K", "21"))            # how many of the 21 products to keep in stock
SPEC_ROBOTS = int(os.environ.get("GB_SPEC_ROBOTS", "8"))   # most robots that may hold speculative stock
STOCK_NEAR = (int(os.environ.get("GB_NEAR_MIN", "3")), int(os.environ.get("GB_NEAR_MAX", "5")))  # steps from a load cell
# Strategy E: a docked truck may take one more order along, and wait for it, when that earns more per tick.
TOPUP = os.environ.get("GB_TOPUP", "0") == "1"
TOPUP_WAIT = float(os.environ.get("GB_TOPUP_WAIT", "10"))      # ticks the truck is assumed to wait for the new order
TOPUP_LOSS = float(os.environ.get("GB_TOPUP_LOSS", "5"))       # points the orders already loaded may lose (slack guard)
TOPUP_GAIN = float(os.environ.get("GB_TOPUP_GAIN", "0"))       # points per tick the trip must gain
# Strategy D: routes avoid hub nodes (betweenness centrality), more so in rush hour, but not near the stop itself.
CENTRAL = float(os.environ.get("GB_CENTRAL", "0"))             # penalty strength; 0 = off
CENTRAL_RUSH = float(os.environ.get("GB_CENTRAL_RUSH", "1.5")) # multiplier in rush hour (and 1/this outside it)
CENTRAL_SOURCES = int(os.environ.get("GB_CENTRAL_SOURCES", "24"))
CENTRAL_NEAR = int(os.environ.get("GB_CENTRAL_NEAR", "6"))     # no penalty this many road steps from the goal
# Strategy A: do not claim orders a rival is clearly closer to (they win the same-tick claim race).
RIVAL = os.environ.get("GB_RIVAL", "0") == "1"
RIVAL_MARGIN = float(os.environ.get("GB_RIVAL_MARGIN", "1"))   # ticks the rival must be closer by before we skip the order
# Strategy F (v4): start picking for a truck only when it is this many ticks from docking (GB_JIT=0 gives v3, picking at claim),
# so robots do not stand at the bay holding items while another truck's items wait.
JIT = float(os.environ.get("GB_JIT", "14"))
# Batching: keep adding orders while points per tick of truck time stays above FILL x the best so far (1 = only when it improves).
FILL = float(os.environ.get("GB_FILL", "1"))
# Strategy A2 (hoarding): a truck that may claim (parked, or heading home) also claims up to HOARD extra orders and keeps them
# unloaded in its queue for the next trip. Late deliveries cost little (5 points per 8 ticks), and every order we hold is one a rival cannot take.
HOARD = int(os.environ.get("GB_HOARD", "0"))
HOARD_CUTOFF = int(os.environ.get("GB_HOARD_CUTOFF", "150"))   # no new extras this close to the end of the match
EWMA = 0.98            # decay of the order-frequency count per new order
THINK_SECONDS = 0.35   # start no new batch or map search after this long in one tick
# Benchmarks set GB_DETERMINISTIC=1: the per-tick limit counts work (new map searches, new routes) instead of
# wall-clock seconds, so the same bot on the same seed always plays the same match, whatever the machine is doing.
DETERMINISTIC = os.environ.get("GB_DETERMINISTIC", "0") == "1"
TREE_BUDGET = int(os.environ.get("GB_TREE_BUDGET", "8"))      # new map searches per tick
ROUTE_BUDGET = int(os.environ.get("GB_ROUTE_BUDGET", "10"))   # new truck routes per tick


# Settings per town: map.town.id from match_start -> {PARAMETER: value}. Unknown towns get the defaults above.
# A GB_<PARAMETER> environment variable always wins, so experiments can still override a town.
TOWN_CONFIG = {}
TUNABLE = ("DRIVE_SLACK", "TRIP_COST", "CLAIM_AHEAD", "END_MARGIN", "FILL", "JIT", "CENTRAL", "CENTRAL_RUSH",
           "TOPUP", "TOPUP_WAIT", "TOPUP_LOSS", "TOPUP_GAIN", "RIVAL", "RIVAL_MARGIN")
_DEFAULTS = {name: globals()[name] for name in TUNABLE}


def configure(town_id):
    """Set the tunable numbers for this town. Returns the settings in force."""
    for name, value in _DEFAULTS.items():
        globals()[name] = value
    for name, value in TOWN_CONFIG.get(town_id, {}).items():
        if f"GB_{name}" not in os.environ:
            globals()[name] = value
    return {name: globals()[name] for name in TUNABLE}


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
        self.rush = False
        self.hub = self._hubs() if CENTRAL > 0 else {}
        self.back = {}
        for a, targets in self.adj.items():
            for b, _ in targets:
                self.back.setdefault(b, []).append(a)
        self.position = {node: (lat, lon) for node, lat, lon in data["nodes"]}
        self.stop_at = math.inf  # wall-clock time after which no new map search starts
        self.known, self.built, self.routed_now = set(), 0, 0  # deterministic mode: searches this bot has asked for, and this tick's work

    def _hubs(self):
        """Betweenness centrality scaled to 0..1 (Brandes, from a sample of source nodes), per node."""
        nodes = sorted(self.adj)
        sources = nodes[::max(1, len(nodes) // CENTRAL_SOURCES)][:CENTRAL_SOURCES]
        score = {}
        for src in sources:
            dist, sigma, pred, order, queue, done = {src: 0.0}, {src: 1.0}, {}, [], [(0.0, src)], set()
            while queue:
                d, v = heapq.heappop(queue)
                if v in done:
                    continue
                done.add(v)
                order.append(v)
                for w, seconds in self.adj.get(v, ()):
                    nd = d + seconds
                    if nd < dist.get(w, math.inf) - 1e-9:
                        dist[w], sigma[w], pred[w] = nd, sigma[v], [v]
                        heapq.heappush(queue, (nd, w))
                    elif abs(nd - dist[w]) <= 1e-9 and w not in done:
                        sigma[w] += sigma[v]
                        pred[w].append(v)
            delta = dict.fromkeys(order, 0.0)
            for w in reversed(order):
                for v in pred.get(w, ()):
                    delta[v] += sigma[v] / sigma[w] * (1 + delta[w])
                if w != src:
                    score[w] = score.get(w, 0.0) + delta[w]
        ranked = sorted(score.values())
        top = ranked[int(0.95 * len(ranked))] if ranked else 0
        return {n: min(1.0, v / top) for n, v in score.items()} if top > 0 else {}

    def _near(self, goal):
        """Nodes within CENTRAL_NEAR road steps of the goal, where hubs are not avoided."""
        seen, frontier = {goal}, [goal]
        for _ in range(CENTRAL_NEAR):
            frontier = [a for b in frontier for a in self.back.get(b, ()) if a not in seen]
            seen.update(frontier)
        return seen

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
        scale = CENTRAL * (CENTRAL_RUSH if self.rush else 1 / CENTRAL_RUSH) if self.hub else 0
        near = self._near(goal) if scale else ()
        cost_to, previous, queue = {start: now}, {}, [(now, start)]
        real = {start: now}  # game seconds on arrival; cost_to also carries the hub penalty
        while queue:
            cost, node = heapq.heappop(queue)
            if cost != cost_to[node]:
                continue
            if node == goal:
                path = [goal]
                while path[-1] != start:
                    path.append(previous[path[-1]])
                return path[::-1]
            clock = real[node]
            if node in self.waits:
                wait = self.wait(node, clock)
                cost, clock = cost + wait, clock + wait
            for b, seconds in self.adj.get(node, ()):
                drive = seconds / self.slow.get((node, b), 1)
                extra = drive * scale * self.hub.get(b, 0) if scale and b not in near else 0
                arrival = cost + drive + extra
                if arrival < cost_to.get(b, math.inf) and (node, b) not in self.closed:
                    cost_to[b], previous[b], real[b] = arrival, node, clock + drive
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
        self.me = start["you"]
        self.rival_homes = {pid: node for pid, node in start.get("shops", {}).items() if pid != self.me}
        self.skipped = 0         # orders left alone because a rival was closer
        self.hoard = {}          # truck id -> ids of orders it holds without a plan (claimed, not loaded)
        self.hoard_claims = 0
        self.docked_at = {}      # truck id -> tick it parked at the shop
        self.topups = 0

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
            return points / (back - tick - home_in + TRIP_COST)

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
                if candidate_rate <= current * FILL:
                    break
                stops, current = candidate, max(current, candidate_rate) if FILL < 1 else candidate_rate
            if current > best_rate:
                best, best_rate = stops, current
        return best

    def solo_rate(self, order, tick):
        """Points per tick of truck time for this order alone (the drive home is taken to equal the drive out)."""
        drive = self.roads.ticks(self.home, order["node"])
        depart = tick + PREP_BASE + PREP_PER_ITEM * len(order["items_required"])
        return self.points(order, depart + drive) / (depart + 2 * drive - tick + 1)

    def contested(self, order, rivals):
        """True when a rival that can claim now (a truck parked or heading home) is clearly closer to the customer than we are."""
        mine = self.roads.ticks(self.home, order["node"])
        return any(self.roads.ticks(home, order["node"]) < mine - RIVAL_MARGIN for home in rivals)

    def top_up(self, queue, available, tick):
        """An open order worth adding to a loaded queue: it must raise points per tick of truck time, and the
        orders already in the queue may lose at most TOPUP_LOSS points to the extra waiting."""
        stops = list(self.best_order(queue, tick))
        before, back = self.trip(stops, tick)
        rate = before / (back - tick + TRIP_COST)
        near = sorted(available, key=lambda o: self.roads.ticks(stops[-1]["node"], o["node"]))[:6]
        depart = tick + TOPUP_WAIT
        best, best_rate = None, rate + TOPUP_GAIN
        for order in near:
            for i in range(len(stops) + 1):
                new = stops[:i] + [order] + stops[i:]
                points, back = self.trip(new, depart)
                kept = sum(self.points(o, self._arrival(new, o, depart)) for o in stops)
                if kept < before - TOPUP_LOSS:
                    continue
                value = points / (back - tick + TRIP_COST)
                if value > best_rate:
                    best, best_rate = order, value
        return best

    def _arrival(self, stops, target, depart):
        at, tick = self.home, depart
        for order in stops:
            tick += self.roads.ticks(at, order["node"])
            if order is target:
                return tick
            tick += self.stop_ticks
            at = order["node"]

    def actions(self, trucks, orders, tick, all_trucks=()):
        actions, leaving = [], set()
        self.roads.ticks(self.home, self.home)  # the map search from home is always needed
        self.roads.stop_at = time.perf_counter() + THINK_SECONDS
        self.roads.built = self.roads.routed_now = 0
        available = [o for o in orders.values() if o["status"] == "open"]
        if RIVAL and self.rival_homes:
            can_claim = {t["owner"] for t in all_trucks if t["owner"] != self.me and t["status"] in ("docked", "returning")}
            rivals = [self.rival_homes[p] for p in can_claim if p in self.rival_homes]
            kept = [o for o in available if not self.contested(o, rivals)]
            self.skipped += len(available) - len(kept)
            available = kept
        waiting, eligible = [], {}
        for truck in trucks:
            queue = [orders[o] for o in truck["queue"] if o in orders]
            held = {i for i in self.hoard.get(truck["id"], ()) if i in truck["queue"]}
            self.hoard[truck["id"]] = [i for i in self.hoard.get(truck["id"], ()) if i in held]
            hoarded = [o for o in queue if o["id"] in held]
            queue = [o for o in queue if o["id"] not in held]     # the planned part of the queue
            if truck["status"] in ("docked", "returning"):
                eligible[truck["id"]] = (truck, len(truck["queue"]) + len(truck.get("cargo", ())))
            if truck["status"] == "docked":
                self.docked_at.setdefault(truck["id"], tick)
            else:
                self.docked_at.pop(truck["id"], None)
            if truck["status"] == "docked" and queue:
                if (TOPUP and len(queue) < self.batch_size and tick - self.docked_at[truck["id"]] <= 2 * TOPUP_WAIT
                        and all(o["ready_at_tick"] is not None and o["ready_at_tick"] <= tick for o in queue)):
                    extra = self.top_up(queue, available, tick)
                    if extra:
                        actions.append({"type": "claim", "truck": truck["id"], "order": extra["id"]})
                        available.remove(extra)
                        self.topups += 1
                        continue
                if all(o["ready_at_tick"] is not None and o["ready_at_tick"] <= tick for o in queue):
                    stops = self.best_order(queue[:self.batch_size], tick)
                    actions.append({"type": "dispatch", "truck": truck["id"], "stops": [o["id"] for o in stops]})
                    leaving.add(truck["id"])
            elif not queue:
                home_in = self.home_in(truck, tick)
                if home_in is not None and home_in <= CLAIM_AHEAD:
                    waiting.append((home_in, truck["id"], hoarded))
        for home_in, truck_id, hoarded in sorted(waiting, key=lambda w: w[:2]):
            if self.roads.out_of_time():
                break  # the other trucks claim next tick
            chosen = self.batch(available + hoarded, tick, home_in)
            room = self.batch_size - len(hoarded)    # a truck holds at most 5 claims, held orders included
            for order in chosen:
                if order in hoarded:
                    self.hoard[truck_id].remove(order["id"])   # now part of the plan: picked and driven
                elif room > 0:
                    actions.append({"type": "claim", "truck": truck_id, "order": order["id"]})
                    available.remove(order)
                    room -= 1
                    eligible[truck_id] = (eligible[truck_id][0], eligible[truck_id][1] + 1)
        if HOARD and tick < self.end - HOARD_CUTOFF:
            for truck_id, (truck, claims) in sorted(eligible.items()):
                while len(self.hoard[truck_id]) < HOARD and claims < self.batch_size and available and not self.roads.out_of_time():
                    best = max(available, key=lambda o: self.solo_rate(o, tick))
                    if self.points(best, tick + self.roads.ticks(self.home, best["node"]) + PREP_BASE) <= 0:
                        break
                    actions.append({"type": "claim", "truck": truck_id, "order": best["id"]})
                    available.remove(best)
                    self.hoard[truck_id].append(best["id"])
                    self.hoard_claims += 1
                    claims += 1
        return actions, leaving


    def routes(self, state, trucks, dispatched):
        """`route` actions for trucks whose target, traffic or closures changed."""
        closed = [event["edges"] for event in state["events"]]
        traffic = (state["traffic"]["slow_edges"], closed)
        if traffic != self.traffic:
            self.traffic, self.version = traffic, self.version + 1
            self.roads.slow = {(a, b): factor for a, b, factor in traffic[0]}
            self.roads.closed = {tuple(edge) for edges in closed for edge in edges}
        orders = {o["id"]: o for o in state["orders"]}
        self.roads.rush = bool(state.get("rush_hour"))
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
        # Waiting spots for robots holding stock: close to the bays, but off the load cells and their doorstep.
        near_bay = self._distances({tuple(c) for b in shop["bays"] for c in b["load_cells"]})
        spots = {c for c, d in near_bay.items() if STOCK_NEAR[0] <= d <= STOCK_NEAR[1]}
        self.to_stock = self._distances(spots or {c for c in self.floor if c[1] >= self.height - 3})
        self.jobs = {}     # robot id -> {"truck": truck id, "picks": [product, ...]}; "spec": True without a truck
        self.stuck = Counter()
        self.homes = {}                           # truck id -> ticks until it is docked (set by Bot each tick)
        self.hoarded = set()                      # claimed orders that have no plan yet: nothing is picked for them
        self.freq, self.seen = Counter(), set()   # EWMA of how often each product is ordered
        self.prepicked = Counter()                # products picked ahead, and how many were later loaded
        self.stock_hits = Counter()

    def observe(self, orders):
        for order in orders.values():
            if order["id"] not in self.seen:
                self.seen.add(order["id"])
                for kind in self.freq:
                    self.freq[kind] *= EWMA
                for kind in order["items_required"]:
                    self.freq[kind] += 1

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
        for bot in bots:
            job = self.jobs.get(bot["id"])
            if job and job.get("spec") and not job["picks"]:
                del self.jobs[bot["id"]]
        self._assign_orders(bots, trucks, orders)
        if PREPICK:
            self._assign_stock(bots)

    def _assign_stock(self, bots):
        """Idle robots fetch one of each popular product, most ordered first. Real orders always come first."""
        held = Counter()
        holders = 0
        for bot in bots:
            job = self.jobs.get(bot["id"])
            if job is None and bot["inventory"]:
                held.update(bot["inventory"])
                holders += 1
            elif job and job.get("spec"):
                held.update(job["picks"])
                held.update(bot["inventory"])
                holders += 1
        wanted = [k for k, _ in self.freq.most_common(SPEC_K)]
        missing = sorted((k for k in wanted if held[k] < 1), key=lambda k: self.shelf_x[k])
        free = [b for b in bots if b["id"] not in self.jobs and not b["inventory"]]
        for i in range(0, len(missing), self.capacity):
            if holders >= SPEC_ROBOTS or not free:
                return
            picks = missing[i:i + self.capacity]
            bot = min(free, key=lambda b: self.to_item[picks[0]].get(tuple(b["position"]), FAR))
            self.jobs[bot["id"]] = {"truck": None, "picks": picks, "spec": True}
            self.prepicked.update(picks)
            free.remove(bot)
            holders += 1

    def _assign_orders(self, bots, trucks, orders):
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
                if order_id in orders and order_id not in self.hoarded:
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
                    goals[bot] = self.to_stock if (PREPICK and inventory[bot]) else self.to_parking
                elif job["picks"]:
                    here = next((k for k in job["picks"] if (cell, k) in self.shelf_at), None)
                    if here is not None:
                        busy[bot] = {"bot": bot, "action": "pick_up", "item_id": self.shelf_at[(cell, here)]}
                        job["picks"].remove(here)
                        inventory[bot].append(here)
                    else:
                        goals[bot] = self.to_item[job["picks"][0]]
                elif job["truck"] is None:
                    del self.jobs[bot]
                    goals[bot] = self.to_stock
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
            return (job is None or bool(job.get("spec")), -self.stuck[bot], bool(job and job["picks"]), bot)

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
        self.town = start.get("map", {}).get("town", {}).get("id")
        self.config = configure(self.town)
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
        self.shop.observe(orders)
        trucks = [t for t in state["trucks"] if t["owner"] == self.me]
        actions, leaving = self.fleet.actions(trucks, orders, state["tick"], state["trucks"])
        self.shop.hoarded = {i for ids in self.fleet.hoard.values() for i in ids}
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
