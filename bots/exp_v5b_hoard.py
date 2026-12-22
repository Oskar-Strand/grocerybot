"""EKSPERIMENT V5b+H-sluttclaim: som bots/frozen_v5b.py, men med GB_HOARD_END=1 claimer biler som ikke rekker
en ny levering før slutt, åpne ordrer som en rival fortsatt rekker å levere, og gir dem tilbake (unassign, 5 poeng
hver) i de to siste rundene, så vi slipper −50 per ordre. Robotene plukker aldri disse ordrene, så de kan alltid gis
tilbake. Testet først: unassign i siste runde virker (simulator og practice, +135 for 3 ordrer).

    GB_HOARD_WINDOW=40   de siste så mange rundene
    GB_HOARD_MARGIN=2    rivalen må rekke ordren med så mange runder til gode
"""
import heapq
import importlib.util
import os
from collections import Counter

_spec = importlib.util.spec_from_file_location(f"_frozen_v5b_for_hoard_{os.getpid()}_{id(object())}",
                                               os.path.join(os.path.dirname(os.path.abspath(__file__)), "frozen_v5b.py"))
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

HOARD = os.environ.get("GB_HOARD_END", "0") == "1"
WINDOW = int(os.environ.get("GB_HOARD_WINDOW", "40"))
MARGIN = float(os.environ.get("GB_HOARD_MARGIN", "2"))


def _dijkstra(adj, src, scale):
    dist, q = {src: 0.0}, [(0.0, src)]
    while q:
        d, v = heapq.heappop(q)
        if d > dist.get(v, 1e18):
            continue
        for u, w in adj.get(v, ()):
            if d + w < dist.get(u, 1e18):
                dist[u] = d + w
                heapq.heappush(q, (d + w, u))
    return {n: s * scale for n, s in dist.items()}


class Bot(base.Bot):
    def __init__(self, start):
        super().__init__(start)
        self.last = start["ticks"] - 1
        self.rival_homes = {pid: node for pid, node in (start.get("shops") or {}).items() if pid != self.me}
        roads = self.fleet.roads
        self.scale = base.DRIVE_SLACK / roads.tick_seconds
        self.rev = {}
        for a, targets in roads.adj.items():
            for b, sec in targets:
                self.rev.setdefault(b, []).append((a, sec))
        self.trees_from, self.trees_to = {}, {}
        self.hoarded = set()
        self.hstats = Counter()
        self.hstats_won_seen = set()

    def _prepare(self, tick):
        """Kjøretider fra og til rivalenes butikker, én om gangen før vinduet starter."""
        if tick < self.last - WINDOW - 2 * len(self.rival_homes) - 2:
            return
        for pid, home in self.rival_homes.items():
            if pid not in self.trees_from:
                self.trees_from[pid] = _dijkstra(self.fleet.roads.adj, home, self.scale)
                return
            if pid not in self.trees_to:
                self.trees_to[pid] = _dijkstra(self.rev, home, self.scale)
                return

    def _actions(self, state):
        if not HOARD:
            return super()._actions(state)
        tick = state["tick"]
        self._prepare(tick)
        orders = {o["id"]: o for o in state["orders"]}
        # Hamstrede ordrer skjules for resten av boten: robotene plukker dem aldri, og bilen drar uten dem.
        if self.hoarded:
            trucks = []
            for t in state["trucks"]:
                if t["owner"] == self.me and any(o in self.hoarded for o in t["queue"]):
                    t = dict(t, queue=[o for o in t["queue"] if o not in self.hoarded])
                trucks.append(t)
            state = dict(state, trucks=trucks)
        actions = super()._actions(state)
        if tick >= self.last - 1:
            for oid in list(self.hoarded):
                o = orders.get(oid)
                if o is not None and o.get("by") == self.me and o["status"] == "claimed" and not o.get("items_delivered"):
                    actions.append({"type": "unassign", "truck": o["truck"], "order": oid})
                    self.hstats["unassign"] += 1
            return actions
        if tick < self.last - WINDOW or len(self.trees_to) < len(self.rival_homes):
            return actions
        for oid in list(self.hoarded):   # telling: vant vi kappløpet?
            o = orders.get(oid)
            if o is not None and o.get("by") == self.me and oid not in self.hstats_won_seen:
                self.hstats_won_seen.add(oid)
                self.hstats["won"] += 1
        left = self.last - tick
        sent = {a.get("order") for a in actions if a.get("type") == "claim"}
        busy = {a.get("truck") for a in actions if a.get("type") in ("claim", "dispatch")}
        open_orders = [o for o in orders.values() if o["status"] == "open" and o["id"] not in sent]
        if not open_orders:
            return actions
        roads, home = self.fleet.roads, self.fleet.home

        def prep(o):
            return base.PREP_BASE + base.PREP_PER_ITEM * len(o["items_required"])
        rival_trucks = [t for t in state["trucks"] if t["owner"] != self.me and t["status"] in ("docked", "returning")]

        def rival_time(o):
            best = 1e9
            for t in rival_trucks:
                to_home = self.trees_to.get(t["owner"], {})
                from_home = self.trees_from.get(t["owner"], {})
                back = 0.0 if t["status"] == "docked" else to_home.get(t["node"], 1e9)
                best = min(best, back + prep(o) + from_home.get(o["node"], 1e9))
            return best
        candidates = sorted((o for o in open_orders if rival_time(o) + MARGIN <= left), key=lambda o: -o["reward"])
        if not candidates:
            return actions
        for truck in state["trucks"]:
            if truck["owner"] != self.me or truck["status"] not in ("docked", "returning") or truck["id"] in busy:
                continue
            home_in = self.fleet.home_in(truck, tick)
            if home_in is None:
                continue
            # bare biler som ikke rekker en ny levering før slutt
            if any(home_in + prep(o) + roads.ticks(home, o["node"]) <= left for o in open_orders):
                continue
            full = [o for o in orders.values() if o.get("truck") == truck["id"] and o.get("by") == self.me]
            room = self.fleet.batch_size - len(full)
            while room > 0 and candidates:
                o = candidates.pop(0)
                actions.append({"type": "claim", "truck": truck["id"], "order": o["id"]})
                self.hoarded.add(o["id"])
                self.hstats["sent"] += 1
                room -= 1
        return actions
