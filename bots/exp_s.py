"""EKSPERIMENTER S1–S4 mot raske rivaler (2026-12-22): kopi av ai.py med flagg, av som standard.
    S1-straks  GB_CLAIM_AHEAD=1000: en tom bil på vei hjem claimer uansett avstand (ingen kode, bare parameter)
    S2-fyll    GB_S2=1: en dokket bil med ledig plass fyller på med nære ordrer mens den laster (vindu GB_S2_WINDOW=15 tick)
    S3-tett    GB_S3=1: en ferdig lastet bil med færre enn GB_S3_MIN=4 ordrer venter opptil GB_S3_WAIT=6 tick hjemme,
               og claimer imens bare ordrer høyst GB_S3_NEAR=3 tick fra et av stoppene
    S4-reserve GB_S4=1: ordrer der en rivalbil som kan claime nå (i butikken eller på vei hjem) er mer enn GB_S4_MARGIN=1
               tick raskere fram, tas ut av partiet, så bilen claimer noe annet i stedet for å tape og stå tom
"""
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
# Strategy F (v4): start picking for a truck only when it is this many ticks from docking (GB_JIT=0 gives v3, picking at claim),
# so robots do not stand at the bay holding items while another truck's items wait.
JIT = float(os.environ.get("GB_JIT", "14"))
# Batching: keep adding orders while points per tick of truck time stays above FILL x the best so far (1 = only when it improves).
FILL = float(os.environ.get("GB_FILL", "1"))
# v5 experiments (all off = v4). V5: while a truck waits for its picking (parked for at most V5_WINDOW ticks, or on its way home) it keeps
# claiming a near order when that raises points per tick of truck time and the orders it already holds lose at most V5_LOSS points. The extra
# order is picked in parallel, so no departure is delayed more than the ticks the truck has been parked.
V5 = os.environ.get("GB_V5", "0") == "1"
V5_WINDOW = float(os.environ.get("GB_V5_WINDOW", "3"))
V5_LOSS = float(os.environ.get("GB_V5_LOSS", "5"))
V5_GAIN = float(os.environ.get("GB_V5_GAIN", "0"))      # points per tick the extra order must add
V5_PIPE = float(os.environ.get("GB_V5_PIPE", "12"))     # ticks from parking to departure (measured 12.5)
# V5_T: do not claim a batch that earns less than T points per tick of truck time, unless the truck has waited V5_T_WAIT ticks (0 = off).
V5_T = float(os.environ.get("GB_V5_T", "6.6"))     # V5b is the default from 2026-12-22 (ranked test); GB_V5_T=0 plays as v4
V5_T_WAIT = float(os.environ.get("GB_V5_T_WAIT", "6"))
# V5c: T follows the board instead of being fixed. Over the last V5C_N ticks it measures how many orders expired unused, how many open orders
# there are and how many of our claims lost the race. T goes to 0 when many orders go unused and to V5_T when the board is contested.
# Start bug seen in ranked 2026-12-22 (Oslo, 9 players): an empty docked truck was skipped when the tick's time ran out
# (only t1-t3 claimed on tick 0), and the threshold held it back because its wait counter went to 0 on every tick
# without open orders (orders came every 3 ticks and were gone the next), so t3-t5 stood empty until tick 36.
DOCKFIX = os.environ.get("GB_DOCKFIX", "0") == "1"   # an empty docked truck is never skipped by time or held by the threshold
V5C = os.environ.get("GB_V5C", "0") == "1"
S2 = os.environ.get("GB_S2", "0") == "1"
S2_WINDOW = float(os.environ.get("GB_S2_WINDOW", "15"))
S3 = os.environ.get("GB_S3", "0") == "1"
S3_MIN = int(os.environ.get("GB_S3_MIN", "4"))
S3_WAIT = float(os.environ.get("GB_S3_WAIT", "6"))
S3_NEAR = float(os.environ.get("GB_S3_NEAR", "3"))
S4 = os.environ.get("GB_S4", "0") == "1"
S4_MARGIN = float(os.environ.get("GB_S4_MARGIN", "1"))
V5C_OBS = V5C or os.environ.get("GB_V5C_OBS", "0") == "1"      # measure the signals without acting on them
V5C_N = int(os.environ.get("GB_V5C_N", "60"))
V5C_OPEN_HI = float(os.environ.get("GB_V5C_OPEN_HI", "7"))     # open orders per player at or above this: not contested (T = 0)
V5C_OPEN_LO = float(os.environ.get("GB_V5C_OPEN_LO", "2.5"))   # at or below this: fully contested (T = V5_T)
V5C_LOST = float(os.environ.get("GB_V5C_LOST", "0.3"))         # share of lost claim races that counts as fully contested
V5C_EXP_LO = float(os.environ.get("GB_V5C_EXP_LO", "0.1"))     # share of orders that expire unused: below this T is not lowered
V5C_EXP_HI = float(os.environ.get("GB_V5C_EXP_HI", "0.3"))     # at or above this there is plenty to spare (T = 0)
THINK_SECONDS = 0.35   # start no new batch or map search after this long in one tick
# Benchmarks set GB_DETERMINISTIC=1: the per-tick limit counts work (new map searches, new routes) instead of
# wall-clock seconds, so the same bot on the same seed always plays the same match, whatever the machine is doing.
DETERMINISTIC = os.environ.get("GB_DETERMINISTIC", "0") == "1"
TREE_BUDGET = int(os.environ.get("GB_TREE_BUDGET", "8"))      # new map searches per tick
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
        self.stats = Counter()   # how often an experiment fired
        self.docked_at = {}      # truck id -> tick it parked at the shop
        self.holdoff = Counter() # truck id -> ticks it has waited for a batch above V5_T
        self.last_rate = 0.0
        self.events = deque()    # (tick, kind): expired, rival, mine, lost, sent
        self.prev_open = {}      # open order id -> expires_tick
        self.sent = 0            # claims sent last tick
        self.players = max(1, len(start.get("shops", {})))
        self.me = start["you"]
        self.ready_since = {}    # S3: truck id -> first tick all its orders were loaded
        self.all_trucks = []     # S4: every truck this tick, the rivals' too
        self.rival_trees = {}
        if S4:
            for pid, node in (start.get("shops") or {}).items():
                if pid != self.me:
                    self.rival_trees[pid] = self.roads._tree(node)

    def likely_lost(self, order):
        """S4: a rival truck that can claim now gets there more than S4_MARGIN ticks before our docked truck would."""
        ours = self.roads.ticks(self.home, order["node"])
        scale = DRIVE_SLACK / self.roads.tick_seconds
        for t in self.all_trucks:
            if t["owner"] == self.me or t["status"] not in ("docked", "returning"):
                continue
            if t["status"] == "docked" and t["owner"] in self.rival_trees:
                theirs = self.rival_trees[t["owner"]].get(order["node"], FAR) * scale
            else:
                theirs = self.roads._guess(t["node"], order["node"])
            if theirs + S4_MARGIN < ours:
                return True
        return False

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

        if S4:
            kept = [o for o in orders if not self.likely_lost(o)]
            self.stats["s4_skipped"] += len(orders) - len(kept)
            orders = kept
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
        self.last_rate = best_rate
        return best

    def observe(self, orders, tick, rejected):
        """V5c signals. The state lists open orders and our own claims only, so an order that vanishes before it should expire was taken by a rival."""
        now_open = {i: o["expires_tick"] for i, o in orders.items() if o["status"] == "open"}
        for i, expires in self.prev_open.items():
            if i not in now_open:
                order = orders.get(i)
                self.events.append((tick, "mine" if order is not None and order.get("by") == self.me else "expired" if tick >= expires - 1 else "rival"))
        self.prev_open = now_open
        self.events.extend((tick, "lost") for r in rejected if "Contested" in r.get("reason", ""))
        self.events.extend((tick, "sent") for _ in range(self.sent))
        while self.events and self.events[0][0] <= tick - V5C_N:
            self.events.popleft()

    def signals(self):
        """(share of orders that expired unused, share of our claims that lost, open orders) over the last V5C_N ticks."""
        count = Counter(kind for _, kind in self.events)
        resolved = count["expired"] + count["rival"] + count["mine"]
        return (count["expired"] / resolved if resolved >= 5 else 0.0, count["lost"] / count["sent"] if count["sent"] >= 3 else 0.0, len(self.prev_open))

    def adaptive_t(self):
        expired, lost, open_orders = self.signals()
        per_player = open_orders / self.players
        contested = max(min(1.0, max(0.0, (V5C_OPEN_HI - per_player) / (V5C_OPEN_HI - V5C_OPEN_LO))), min(1.0, lost / V5C_LOST))
        spare = min(1.0, max(0.0, (expired - V5C_EXP_LO) / (V5C_EXP_HI - V5C_EXP_LO)))
        return V5_T * contested * (1 - spare)

    def top_up(self, queue, available, tick, home_in, since_dock):
        """An open order worth adding to a truck that is still waiting for its picking (V5)."""
        ready = tick + home_in + max(0.0, V5_PIPE - since_dock)
        stops = list(self.best_order(queue, ready))
        before, back = self.trip(stops, ready)
        rate = before / (back - tick - home_in + TRIP_COST)
        near = sorted(available, key=lambda o: self.roads.ticks(stops[-1]["node"], o["node"]))[:6]
        delay = since_dock if home_in == 0 else 0     # a parked truck leaves later by the ticks it has already stood
        best, best_rate = None, rate + V5_GAIN
        for order in near:
            for i in range(len(stops) + 1):
                new = stops[:i] + [order] + stops[i:]
                points, back = self.trip(new, ready + delay)
                if sum(self.points(o, self._arrival(new, o, ready + delay)) for o in stops) < before - V5_LOSS:
                    continue
                value = points / (back - tick - home_in + TRIP_COST)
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

    def actions(self, trucks, orders, tick):
        actions, leaving = [], set()
        self.roads.ticks(self.home, self.home)  # the map search from home is always needed
        self.roads.stop_at = time.perf_counter() + THINK_SECONDS
        self.roads.built = self.roads.routed_now = 0
        available = [o for o in orders.values() if o["status"] == "open"]
        waiting = []
        for truck in trucks:
            queue = [orders[o] for o in truck["queue"] if o in orders]
            if truck["status"] == "docked":
                self.docked_at.setdefault(truck["id"], tick)
            else:
                self.docked_at.pop(truck["id"], None)
            loaded = bool(queue) and all(o["ready_at_tick"] is not None and o["ready_at_tick"] <= tick for o in queue)
            if truck["status"] == "docked" and loaded:
                self.ready_since.setdefault(truck["id"], tick)
            else:
                self.ready_since.pop(truck["id"], None)
            hold = (S3 and truck["status"] == "docked" and loaded and len(queue) < S3_MIN
                    and tick - self.ready_since.get(truck["id"], tick) < S3_WAIT)
            if (V5 or S2 or hold) and queue and len(truck["queue"]) + len(truck.get("cargo", ())) < self.batch_size and not self.roads.out_of_time():
                since = tick - self.docked_at.get(truck["id"], tick)
                waiting_for_picking = truck["status"] == "docked" and since <= (S2_WINDOW if S2 else V5_WINDOW) and not loaded
                look = (V5 and (waiting_for_picking or truck["status"] == "returning")) or (S2 and waiting_for_picking) or hold
                if look:
                    self.stats["v5_looked"] += 1
                    pool = available
                    if hold:   # S3: only orders close to one of the stops
                        pool = [o for o in available if min(self.roads.ticks(q["node"], o["node"]) for q in queue) <= S3_NEAR]
                    extra = self.top_up(queue, pool, tick, 0 if truck["status"] == "docked" else self.home_in(truck, tick) or 0, since) if pool else None
                    if extra:
                        actions.append({"type": "claim", "truck": truck["id"], "order": extra["id"]})
                        available.remove(extra)
                        self.stats["v5_added"] += 1
                        continue
            if truck["status"] == "docked" and queue:
                if hold:
                    self.stats["s3_held"] += 1
                    continue
                if all(o["ready_at_tick"] is not None and o["ready_at_tick"] <= tick for o in queue):
                    stops = self.best_order(queue[:self.batch_size], tick)
                    actions.append({"type": "dispatch", "truck": truck["id"], "stops": [o["id"] for o in stops]})
                    leaving.add(truck["id"])
            elif not queue:
                home_in = self.home_in(truck, tick)
                if home_in is not None and home_in <= CLAIM_AHEAD:
                    waiting.append((home_in, truck["id"]))
        for home_in, truck_id in sorted(waiting):
            docked = DOCKFIX and home_in == 0
            if self.roads.out_of_time() and not docked:
                break  # the other trucks claim next tick (an empty docked truck still claims, from rough driving times)
            room = self.batch_size    # a truck holds at most 5 claims
            chosen = self.batch(available, tick, home_in)
            threshold = self.adaptive_t() if V5C else V5_T
            if threshold and chosen and self.last_rate < threshold and self.holdoff[truck_id] < V5_T_WAIT and not docked:
                self.holdoff[truck_id] += 1
                self.stats["v5_held"] += 1
                continue
            if chosen or not DOCKFIX:   # a tick without orders does not restart the wait
                self.holdoff[truck_id] = 0
            for order in chosen:
                if room > 0:
                    actions.append({"type": "claim", "truck": truck_id, "order": order["id"]})
                    available.remove(order)
                    room -= 1
        self.sent = sum(a["type"] == "claim" for a in actions)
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
        self.fleet.all_trucks = state["trucks"]
        trucks = [t for t in state["trucks"] if t["owner"] == self.me]
        if V5C_OBS:
            self.fleet.observe(orders, state["tick"], state.get("rejected", []))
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
