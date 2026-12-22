"""v6: ny claim-strategi oppå v4. Ruting (Roads, routes), plukking og lasting (Shop) hentes uendret fra bots/frozen_v4.py;
bare Fleet.actions (claim og avreise) er ny.

Hvert tick, for alle biler som kan claime (dokket eller på vei hjem, med ledig plass), samlet:
  * Hver bil har en plan: ordrene den har, i kjørerekkefølge, og når den kan dra.
    Planens verdi = forventede poeng − LAMBDA × biltid (fra nå til bilen er hjemme igjen, pluss TRIP_COST for å laste).
  * Grådig over hele brettet: legg den ordren inn hos den bilen, og på den plassen i ruta, som øker verdien mest
    (ekstra kjøretid i veinettet, forsinkelse for ordrene bilen alt har, sen levering, slutten av kampen).
    Gjenta til ingen ordre gir mer enn den koster.
  * En tom bil, dokket eller under AHEAD tick fra butikken, tar alltid den beste ordren som finnes (ingen terskel), hvis den rekker
    å levere den. Da plukker robotene før bilen er inne (v4 sin JIT), i stedet for at bilen kommer hjem tom og venter.
  * Nye ordrer vurderes i samme tick som de kommer.
  * En lastet bil drar når den er full, eller når ingen ordre lenger gir mer enn den koster (forsinkelsen er med i kostnaden).

LAMBDA er prisen på ett bil-tick i poeng (ikke en terskel): det en bil tjener per tick hos de beste rivalene (~6,5).
Kjøretider kommer fra søketrær i veinettet; mangler treet fra a, brukes treet fra b baklengs før luftlinje.

    GB_V6_LAMBDA=6     poeng per bil-tick
    GB_V6_TREES=24     nye søketrær per tick (deterministisk modus)
    GB_V6_POOL=30      flest åpne ordrer som vurderes per tick
    GB_V6_AHEAD=20     en tom bil på vei hjem så nær butikken tar også alltid den beste ordren (0 = bare dokkede biler, v6 første versjon)
"""
import importlib.util
import os
import time
from collections import Counter

_spec = importlib.util.spec_from_file_location(f"_frozen_v4_for_v6_{os.getpid()}_{id(object())}",
                                               os.path.join(os.path.dirname(os.path.abspath(__file__)), "frozen_v4.py"))
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

LAMBDA = float(os.environ.get("GB_V6_LAMBDA", "6"))
POOL = int(os.environ.get("GB_V6_POOL", "30"))
AHEAD = float(os.environ.get("GB_V6_AHEAD", "20"))
base.TREE_BUDGET = int(os.environ.get("GB_V6_TREES", "24"))
TRIP_COST = base.TRIP_COST
PREP_BASE, PREP_PER_ITEM = base.PREP_BASE, base.PREP_PER_ITEM


class Fleet(base.Fleet):
    def __init__(self, start):
        super().__init__(start)
        self.claimed_at = {}   # order id -> tick we claimed it

    # Driving times: the tree from a, else the tree from b read backwards, else the normal lookup (builds a tree or guesses).
    def leg(self, a, b):
        roads = self.roads
        if a == b:
            return 0.0
        mine = roads.known if base.DETERMINISTIC else roads.trees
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
        if home_in > base.JIT:            # robots start picking for a returning truck JIT ticks before it docks
            start = max(start, tick + home_in - base.JIT)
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
        roads.stop_at = time.perf_counter() + base.THINK_SECONDS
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


class Bot(base.Bot):
    def __init__(self, start):
        self.me = start["you"]
        self.fleet = Fleet(start)
        self.shop = base.Shop(start)


if __name__ == "__main__":
    base.Bot = Bot
    base.main()
