"""Plays one match in-process and measures it.

A bot is a class `Bot(match_start)` with `actions(state) -> list`. The messages are the ones
the server sends, passed through JSON, so the same file plays here and, through its stdin
loop, live over WebSocket with `grocerybot play` or `grocerybot ranked`.

A bot may expose `robot_status() -> {robot id: "work" | "idle" | "truck" | "blocked"}` for its
last tick. Without it a robot that does nothing counts as idle, or blocked if its move failed.
"""
from collections import Counter
import importlib.util
import json
from pathlib import Path
import time

from . import engine
from .engine import simulation

ME = "you"
CONTESTED = "Contested claim won by another action"
STEP = {"move_up": (0, -1), "move_down": (0, 1), "move_left": (-1, 0), "move_right": (1, 0)}
STATUSES = ("work", "idle", "truck", "blocked")


def load_bot(path):
    path = Path(path).resolve()
    spec = importlib.util.spec_from_file_location(f"bot_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, "Bot", None) or module.StarterBot


def percentile(values, share):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))] if ordered else 0


def run_match(bot_class, seed, town="kongsberg", ticks=None, opponents=0, difficulty="medium", record=False, rival_class=None, reference_rivals=0, log=None):
    """Play one match. Returns (result, replay or None). Rivals are the engine's reference bots, or copies of `rival_class` (self-play).
    With a rival_class, the first `reference_rivals` rivals are still the engine's reference bots (a mixed lobby).
    `log` is an optional ranklog.Logger that gets the same message lines a real client would pass to the AI."""
    engine.require_town(town)
    players = [{"id": ME, "name": "You"}] + [{"id": f"rival{i}", "name": f"Reference {i}"} for i in range(1, opponents + 1)]
    state = simulation.create_match(seed=seed, players=players, difficulty=difficulty, ticks=ticks, town=town)
    rules, shop = state["rules"], state["shop"]
    start = json.loads(json.dumps(simulation.match_start(state, ME)))
    began = time.perf_counter()
    if log:
        log.incoming(json.dumps(start))
    bot = bot_class(start)
    init_ms = (time.perf_counter() - began) * 1000
    copies = {p["id"] for i, p in enumerate(players[1:]) if rival_class and i >= reference_rivals}   # rivals that are copies of rival_class
    rivals = {p["id"]: rival_class(json.loads(json.dumps(simulation.match_start(state, p["id"])))) if p["id"] in copies
              else engine.bots.ReferenceBot(simulation.match_start(state, p["id"])) for p in players[1:]}

    robots = rules["bots_per_player"]
    width, height = shop["grid"]["width"], shop["grid"]["height"]
    visits = [[0] * width for _ in range(height)]
    stuck = [[0] * width for _ in range(height)]
    series = {k: [] for k in ("score", "ms", "rejected", "backtrack", "idle", "truck", "blocked")}
    robot = [Counter() for _ in range(robots)]
    truck_ticks, reasons = Counter(), Counter()
    rush_road = Counter()   # truck ticks on the road, in and outside rush hour
    rush_hours = rules["rush_hours"]
    last_step = [None] * robots
    trips = trip_orders = contested = 0
    each = [Counter() for _ in range(rules["trucks_per_player"])]   # per truck: ticks by state, trips
    frames, seen = [], {}
    fresh_seen = fresh_tried = 0   # orders we saw on their release tick, and how many of them we claimed that tick

    while not state["finished"]:
        message = json.dumps({**simulation.observe(state, ME, copy=False), "response_ms": rules["response_ms"], "controller": "external"})
        before_tick = state["tick"]
        began = time.perf_counter()
        actions = bot.actions(json.loads(message))
        fresh = {o["id"] for o in json.loads(message)["orders"] if o["status"] == "open" and o.get("released_tick") == state["tick"]}
        fresh_seen += len(fresh)
        fresh_tried += len(fresh & {a.get("order") for a in actions if a.get("type") == "claim"})
        if log:
            log.incoming(message)
            log.outgoing(json.dumps({"tick": state["tick"], "actions": actions}))
        json.dumps(actions)
        ms = (time.perf_counter() - began) * 1000
        batch = {ME: {"tick": state["tick"], "actions": actions}}
        for pid, rival in rivals.items():
            if pid in copies:
                batch[pid] = rival.actions(json.loads(json.dumps({**simulation.observe(state, pid, copy=False), "response_ms": rules["response_ms"], "controller": "external"})))
            else:
                batch[pid] = rival.actions(simulation.observe(state, pid, traffic=False))
        before = state["players"][ME]
        state = simulation.step(state, batch)
        player, steps = state["players"][ME], state["shop_steps"][ME]

        rejected = failed_moves = 0
        blocked_moves = set()
        for entry in state["rejected"][ME]:
            if entry["reason"] == CONTESTED:
                contested += 1
                continue
            rejected += 1
            reasons[entry["reason"]] += 1
            if entry["reason"] == "Shop cell occupied":
                blocked_moves.add(actions[entry["action"]]["bot"])
        told = bot.robot_status() if hasattr(bot, "robot_status") else None
        backtrack, now, view = 0, Counter(), []
        for i in range(robots):
            cell, middle = tuple(before["bots"][i]["position"]), None
            picks = 0
            for slot in steps[i]:
                kind = slot[0] if slot else None
                if kind in STEP:
                    dx, dy = STEP[kind]
                    if last_step[i] == (-dx, -dy):
                        backtrack += 1
                        robot[i]["backtrack"] += 1
                    last_step[i] = (dx, dy)
                    cell = (cell[0] + dx, cell[1] + dy)
                    robot[i]["moves"] += 1
                elif kind:
                    last_step[i] = None
                    picks += kind == "pick_up"
                visits[cell[1]][cell[0]] += 1
                middle = middle or cell
            held = player["bots"][i]["inventory"]
            robot[i]["delivered"] += len(before["bots"][i]["inventory"]) + picks - len(held)
            if any(steps[i]):
                status = "work"
            elif told:
                status = told.get(i, "idle")
                status = "blocked" if status == "work" else status
            else:
                status = "blocked" if i in blocked_moves else "idle"
            now[status] += 1
            robot[i][status] += 1
            if status == "blocked":
                stuck[cell[1]][cell[0]] += 1
            view.append([*middle, *cell, held[:], STATUSES.index(status)])

        now_rush = any(a <= simulation.clock_at(rules, before_tick) < b for a, b in rush_hours)
        any_open = any(o["status"] == "open" for o in state["orders"].values())
        for k, (old, truck) in enumerate(zip(before["trucks"], player["trucks"])):
            if old["status"] == "docked" and truck["cargo"] and truck["status"] != "docked":
                trips += 1
                trip_orders += len(truck["cargo"])
                each[k]["trips"] += 1
            if truck["status"] != "docked":
                truck_ticks["road"] += 1
                each[k]["road"] += 1
                rush_road["rush" if now_rush else "other"] += 1
            elif truck["queue"]:
                truck_ticks["loading"] += 1
                each[k]["loading"] += 1
            else:
                key = "empty_with_orders" if any_open else "empty"
                truck_ticks[key] += 1
                each[k][key] += 1
        for key, value in (("score", player["score"]), ("ms", round(ms, 2)), ("rejected", rejected), ("backtrack", backtrack),
                           ("idle", now["idle"]), ("truck", now["truck"]), ("blocked", now["blocked"])):
            series[key].append(value)
        if record:
            changed = {}
            for oid, o in state["orders"].items():
                if o["by"] in (None, ME):
                    row = [o["status"], o["truck"], len(o["items_delivered"]), o["deadline_tick"], o.get("points")]
                    if seen.get(oid) != row:
                        seen[oid] = changed[oid] = row
            frames.append({"robots": view, "orders": changed, "actions": actions, "rejected": state["rejected"][ME], "trucks": [
                {"status": t["status"], "at": [round(c, 5) for c in simulation.truck_position(state, t)[0]],
                 "queue": t["queue"][:], "cargo": t["cargo"][:]} for t in player["trucks"]]})

    orders = state["orders"].values()
    mine = [o for o in orders if o["by"] == ME]
    done = [o for o in mine if o["status"] == "delivered"]
    undelivered = [o for o in mine if o["status"] == "undelivered"]
    delivered_in = Counter()
    for o in done:
        tick_at = o["delivered_at"] / rules["tick_seconds"]
        delivered_in["rush" if any(a <= simulation.clock_at(rules, tick_at) < b for a, b in rush_hours) else "other"] += 1
    total = robots * rules["ticks"]
    # When the points were lost: late deliveries at the delivery tick, expired orders at their expiry, claimed-but-undelivered orders at their deadline.
    bucket = 20
    buckets = rules["ticks"] // bucket + 1
    loss = {"late": [0] * buckets, "expired": [0] * buckets, "undelivered": [0] * buckets}
    truck_index = {t["id"]: k for k, t in enumerate(player["trucks"])}
    for o in done:
        lost = o["reward"] - (o["points"] - o["rush_bonus"])
        loss["late"][min(buckets - 1, int(o["delivered_at"] / rules["tick_seconds"]) // bucket)] += lost
        if o.get("truck") in truck_index:
            each[truck_index[o["truck"]]]["delivered"] += 1
            each[truck_index[o["truck"]]]["late_lost"] += lost
    for o in orders:
        if o["status"] == "expired":
            loss["expired"][min(buckets - 1, (o.get("expires_tick") or 0) // bucket)] += o["reward"]
    for o in undelivered:
        loss["undelivered"][min(buckets - 1, min(o.get("deadline_tick") or rules["ticks"], rules["ticks"]) // bucket)] += o["reward"] + rules["undelivered_penalty"]
        if o.get("truck") in truck_index:
            each[truck_index[o["truck"]]]["undelivered_lost"] += o["reward"] + rules["undelivered_penalty"]
    if log:
        names = {p["id"]: p["name"] for p in players}
        table = sorted(state["players"].items(), key=lambda kv: (-kv[1]["score"], -kv[1].get("delivered", 0)))
        log.incoming(json.dumps({"type": "game_over", "scores": {pid: p["score"] for pid, p in state["players"].items()}, "score": player["score"],
                                 "results": [{"id": pid, "name": names.get(pid, pid), "placement": i + 1, "score": p["score"],
                                              "delivered": p.get("delivered"), "onTime": p.get("on_time")} for i, (pid, p) in enumerate(table)]}))
        log.close()
    result = {
        "town": town, "seed": seed, "difficulty": difficulty, "ticks": rules["ticks"], "opponents": opponents,
        "score": player["score"],
        "rivals": {pid: p["score"] for pid, p in state["players"].items() if pid != ME},
        "orders": {"delivered": len(done), "on_time": player["on_time"], "late": len(done) - player["on_time"],
                   "undelivered": len(undelivered), "expired": sum(o["status"] == "expired" for o in orders), "released": len(orders)},
        "lost": {"late": sum(o["reward"] - (o["points"] - o["rush_bonus"]) for o in done),
                 "undelivered": sum(o["reward"] + rules["undelivered_penalty"] for o in undelivered),
                 "expired": sum(o["reward"] for o in orders if o["status"] == "expired")},
        "rush": {"road_ticks": rush_road["rush"], "delivered": delivered_in["rush"],
                 "other_road_ticks": rush_road["other"], "other_delivered": delivered_in["other"]},
        "claims": {"latency": round(sum(o["claimed_tick"] - o["released_tick"] for o in mine if o.get("claimed_tick") is not None) / max(1, sum(o.get("claimed_tick") is not None for o in mine)), 2),
                   "first_claim": min((o["claimed_tick"] for o in mine if o.get("claimed_tick") is not None), default=None),
                   "first_delivery": round(min((o["delivered_at"] for o in done), default=0) / rules["tick_seconds"], 1),
                   "km_per_order": round(sum(o["distance"] for o in done) / 1000 / max(1, len(done)), 2),
                   "mine": len(mine), "fresh_seen": fresh_seen, "fresh_same_tick": round(fresh_tried / max(1, fresh_seen), 4)},
        "trucks": [{k: c[k] for k in ("road", "loading", "empty_with_orders", "empty", "trips", "delivered", "late_lost", "undelivered_lost")} for c in each],
        "loss_timeline": {"bucket": bucket, **loss},
        "trips": trips, "orders_per_trip": round(trip_orders / trips, 3) if trips else 0,
        "truck_share": {k: round(truck_ticks[k] / (rules["trucks_per_player"] * rules["ticks"]), 4) for k in ("road", "loading", "empty_with_orders", "empty")},
        "robot_share": {k: round(sum(r[k] for r in robot) / total, 4) for k in STATUSES},
        "robots": [{k: r[k] for k in ("delivered", "moves", "backtrack", *STATUSES)} for r in robot],
        "wasted": {"rejected": sum(series["rejected"]), "backtrack": sum(series["backtrack"]), "contested": contested, "reasons": dict(reasons.most_common(5))},
        "time": {"init": round(init_ms, 1), "mean": round(sum(series["ms"]) / len(series["ms"]), 2), "p95": percentile(series["ms"], .95),
                 "max": max(series["ms"]), "limit": rules["response_ms"], "over": sum(v > rules["response_ms"] for v in series["ms"])},
        "series": series, "visits": visits, "stuck": stuck, "shop": shop,
    }
    if not record:
        return result, None
    return result, {
        "town": town, "seed": seed, "ticks": rules["ticks"], "clock": [rules["clock_start"], rules["day_end"]], "shop": shop,
        "home": state["map"] and engine.network.network(state["map"]).nodes[player["home"]],
        "orders": {o["id"]: {"items": o["items_required"], "reward": o["reward"], "address": o["address"]["address"], "at": o["address"]["coordinates"], "released": o["released_tick"]}
                   for o in orders if o["by"] in (None, ME)},
        "score": series["score"], "ms": series["ms"], "frames": frames}


def road_lines(town):
    """The town's roads as [lon, lat, lon, lat] segments, for drawing the replay map."""
    data = engine.towns.town_map(town)
    place = {node: (round(lon, 5), round(lat, 5)) for node, lat, lon in data["nodes"]}
    pairs = {tuple(sorted((a, b))) for a, b, *_ in data["edges"]}
    return {"town": town, "attribution": "© OpenStreetMap contributors (ODbL)", "lines": [[*place[a], *place[b]] for a, b in sorted(pairs)]}
