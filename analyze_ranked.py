#!/usr/bin/env python3
"""Analyse av kamplogger fra ranked (og practice/simulator): python3 analyze_ranked.py [--dir logs/ranked] [--last]

Leser logs/ranked/*.jsonl.gz (skrevet av ranklog.py) og eventuelle *.cli.txt fra ranked.sh (ratingendringen,
som klienten ikke gir videre til boten). Skriver results/ranked/index.json og én fil per kamp for dashboardet,
og <kamp>.summary.md med de tre viktigste funnene ved siden av loggen.

Hva som kan og ikke kan ses: rivalenes claims vises ikke i state. En ordre som forsvinner før den utløper er tatt
av en rival. Hvilken rival gjettes fra hvem som senere kjører til adressen (eller er nærmest om ingen gjør det),
og en rival som til slutt får trukket 50 poeng per ordre har hamstret. Sjekk treffsikkerheten i simulatoren:
python3 analyze_ranked.py --selftest
"""
import argparse
import glob
import heapq
import json
import math
import os
import re
import statistics
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import ranklog   # noqa: E402

TRUCK_FACTOR, TRUCK_MAX_KMH = 1.15, 80   # samme som ai.py
NEAR = 8          # en ordre er «nær butikken» når bilen bruker høyst så mange ticks dit uten trafikk
ENDGAME = 60      # sluttspillet: de siste så mange ticks
VISIT_M = 60      # en rivalbil innen så mange meter fra adressen regnes som levering der


class Map:
    def __init__(self, ms):
        self.coord = {n[0]: (n[2], n[1]) for n in ms.get("nodes", [])}   # node -> (lon, lat)
        cal = ms.get("calibration") or 1.28
        ts = ms.get("rules", {}).get("tick_seconds", 20)
        self.rev = defaultdict(list)
        self.fwd = defaultdict(list)
        for a, b, metres, limit in ms.get("edges", []):
            sec = metres / (min(limit, TRUCK_MAX_KMH) / 3.6 / (cal * TRUCK_FACTOR))
            self.rev[b].append((a, sec / ts))
            self.fwd[a].append((b, sec / ts))
        self.cache = {}

    def _tree(self, start, adj):
        dist, q = {start: 0.0}, [(0.0, start)]
        while q:
            d, v = heapq.heappop(q)
            if d > dist.get(v, 1e18):
                continue
            for u, w in adj.get(v, ()):
                if d + w < dist.get(u, 1e18):
                    dist[u] = d + w
                    heapq.heappush(q, (d + w, u))
        return dist

    def to(self, goal):
        """Ticks fra hver node til goal (uten trafikk)."""
        key = ("to", goal)
        if key not in self.cache:
            self.cache[key] = self._tree(goal, self.rev)
        return self.cache[key]

    def frm(self, start):
        key = ("from", start)
        if key not in self.cache:
            self.cache[key] = self._tree(start, self.fwd)
        return self.cache[key]

    def metres(self, a, b):
        if a not in self.coord or b not in self.coord:
            return 1e9
        (x1, y1), (x2, y2) = self.coord[a], self.coord[b]
        k = math.cos(math.radians((y1 + y2) / 2))
        return 111320 * math.hypot((x1 - x2) * k, y1 - y2)


def near_metres(c, node_xy):
    if not c or not node_xy:
        return 1e9
    k = math.cos(math.radians(c[1]))
    return 111320 * math.hypot((c[0] - node_xy[0]) * k, c[1] - node_xy[1])


def parse_cli(path):
    """Ratingen og plasseringen klienten skrev ut (formatet er ikke dokumentert, så dette leses romslig)."""
    out = {"lines": []}
    if not os.path.exists(path):
        return out
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", open(path, errors="replace").read()).replace("\r", "\n")
    for line in text.splitlines():
        if re.search(r"rating|placement|plass|delta|season", line, re.I):
            out["lines"].append(line.strip()[:200])
            m = re.search(r"(-?\d+(?:\.\d+)?)\s*(?:→|->|to)\s*(-?\d+(?:\.\d+)?)", line)
            if m and re.search(r"rating", line, re.I):
                out["rating_before"], out["rating_after"] = float(m.group(1)), float(m.group(2))
            d = re.search(r"([+-]\d+(?:\.\d+)?)", line)
            if d and re.search(r"rating|delta", line, re.I) and "delta" not in out:
                out["delta"] = float(d.group(1))
    return out


def analyse(path):
    recs = ranklog.read(path)
    ms = next((r for r in recs if r["type"] == "match_start"), None)
    ticks = [r for r in recs if r["type"] == "tick"]
    if not ms or not ticks:
        return None
    over = next((r for r in recs if r["type"] == "game_over"), None)
    mres = next((r for r in recs if r["type"] == "match_results"), None)
    me, home = ms["you"], ms["home"]
    shops = ms.get("shops", {})
    names = dict(ms.get("player_names") or {})
    for r in (over or {}).get("results", []):
        names.setdefault(r["id"], r.get("name"))
    rules = ms.get("rules", {})
    total_ticks = rules.get("ticks", 600)
    penalty = rules.get("undelivered_penalty", 50)
    mp = Map(ms)
    from_home = mp.frm(home)

    # --- ordrene ---
    info, prev_open = {}, set()
    mine_claim, mine_done = {}, {}
    for r in ticks:
        t = r["tick"]
        now_open = set()
        free = sum(1 for x in r["trucks"] if x["o"] == me and x["s"] in ("docked", "returning"))   # biler som kan claime nå
        for o in r["orders"]:
            oid = o["id"]
            if oid not in info and "node" in o:
                info[oid] = {"id": oid, "node": o["node"], "reward": o.get("reward"), "released": o.get("released_tick"),
                             "expires": o.get("expires_tick"), "deadline": o.get("deadline_tick"), "items": len(o.get("items_required") or ()),
                             "seen": t, "outcome": None, "gone": None, "by": None, "claimed": None, "done": None}
            d = info.get(oid)
            if d is None:
                continue
            if o["s"] == "open":
                now_open.add(oid)
                d["open_ticks"] = d.get("open_ticks", 0) + 1
                d["blind_ticks"] = d.get("blind_ticks", 0) + (free == 0)
            elif o.get("by") == me:
                d["outcome"], d["by"] = "mine", me
                if d["claimed"] is None:
                    d["claimed"] = t
                if o["s"] == "delivered" and d["done"] is None:
                    d["done"] = t
        for oid in prev_open - now_open:
            d = info[oid]
            if d["outcome"] is None:
                d["gone"] = t
                d["outcome"] = "expired" if d["expires"] is not None and t >= d["expires"] - 1 else "rival"
        prev_open = now_open
    for d in info.values():
        if d["outcome"] is None:
            d["outcome"] = "open_at_end"

    # --- rivalbiler: spor, status, hvem som kjørte til en ordre ---
    rivals = sorted({t["o"] for r in ticks for t in r["trucks"] if t["o"] != me})
    track = defaultdict(list)          # truck -> [(tick, lon, lat, status)]
    owner = {}
    status_ticks = defaultdict(Counter)
    for r in ticks:
        for t in r["trucks"]:
            owner[t["id"], t["o"]] = t["o"]
            status_ticks[t["o"]][t["s"]] += 1
            if t["o"] != me and t.get("c"):
                track[(t["o"], t["id"])].append((r["tick"], t["c"][0], t["c"][1], t["s"]))
    score_at = {r["tick"]: r.get("scores") or {} for r in ticks}

    def score_up(pid, tk):
        a, b = score_at.get(tk - 1, {}).get(pid), score_at.get(tk + 1, score_at.get(tk, {})).get(pid)
        return a is not None and b is not None and b > a
    for d in info.values():
        if d["outcome"] != "rival":
            continue
        xy = mp.coord.get(d["node"])
        best = None
        for (pid, tid), pts in track.items():
            docked = False   # bilen må ha stått hjemme etter claimet (den laster ordren der) ...
            for tk, x, y, s in pts:
                if tk < d["gone"] - 1:
                    continue
                docked = docked or s == "docked"
                if tk >= d["gone"] and s == "driving" and docked and near_metres((x, y), xy) <= VISIT_M and score_up(pid, tk):
                    if best is None or tk < best[0]:   # ... og eieren må få poeng idet den er ved adressen
                        best = (tk, pid)
                    break
        if best:
            d["by"], d["done"], d["guess"] = best[1], best[0], "levert"
        else:   # ingen kjørte dit: nærmeste rivalbutikk i tid er beste gjetning
            tree = mp.to(d["node"])
            cands = [(tree.get(shops.get(pid), 1e9), pid) for pid in rivals if shops.get(pid) is not None]
            d["by"], d["guess"] = (min(cands)[1] if cands else None), "nærmest"

    # --- tapte claims ---
    lost = []
    by_tick = {r["tick"]: r for r in ticks}
    for r in ticks:
        for rj in r.get("rejected", []):
            if "Contested" not in rj.get("reason", ""):
                continue
            prev = by_tick.get(r["tick"] - 1)
            acts = (prev or {}).get("actions") or []
            if rj["action"] >= len(acts) or acts[rj["action"]].get("type") != "claim":
                continue
            a = acts[rj["action"]]
            d = info.get(a["order"])
            if d is None:
                continue
            tree = mp.to(d["node"])
            ours = Counter(t["s"] for t in prev["trucks"] if t["o"] == me)
            claimer = next((t for t in prev["trucks"] if t["o"] == me and t["id"] == a["truck"]), None)
            rival_time = [(tree.get(t["n"], 1e9), t["o"]) for t in prev["trucks"] if t["o"] != me and t["s"] in ("docked", "returning")]
            fastest = min(rival_time) if rival_time else (None, None)
            lost.append({"tick": prev["tick"], "order": d["id"], "dist_home": round(tree.get(home, 1e9), 1), "reward": d["reward"],
                         "ours": round(tree.get(claimer["n"], 1e9), 1) if claimer else None, "claimer": claimer["s"] if claimer else None,
                         "our_trucks": dict(ours), "winner": d["by"], "winner_guess": d.get("guess"),
                         "fastest_rival": fastest[1], "rival_time": round(fastest[0], 1) if fastest[0] is not None else None,
                         "xy": mp.coord.get(d["node"])})

    # --- våre biler og roboter ---
    mine_trucks = defaultdict(Counter)
    trips, stops_per_trip = 0, []
    prev_status = {}
    robot_wait, robot_actions = 0, 0
    for r in ticks:
        for t in r["trucks"]:
            if t["o"] != me:
                continue
            s = t["s"]
            key = s
            if s == "docked":
                key = "venter" if t.get("q") else "tom_hjemme"
            mine_trucks[t["id"]][key] += 1
            prev_status[t["id"]] = s
        for a in r.get("actions") or []:
            if a.get("type") == "dispatch":
                trips += 1
                stops_per_trip.append(len(a.get("stops", ())))
            elif "bot" in a:
                robot_actions += 1
                robot_wait += a.get("action") == "wait"
    truck_total = Counter()
    for c in mine_trucks.values():
        truck_total.update(c)
    nt = max(1, sum(truck_total.values()))

    # --- rivalene ---
    last_scores = ticks[-1].get("scores") or {}
    final_scores = (over or {}).get("scores") or last_scores
    results = {r["id"]: r for r in (over or {}).get("results", [])}
    released = sum(1 for d in info.values())
    per_rival = {}
    for pid in rivals:
        taken = [d for d in info.values() if d["outcome"] == "rival" and d["by"] == pid]
        lat = [d["gone"] - d["released"] for d in taken if d["released"] is not None]
        end_taken = [d for d in taken if d["gone"] >= total_ticks - ENDGAME]
        end_undelivered = [d for d in end_taken if d.get("guess") != "levert"]
        drop = (last_scores.get(pid, 0) - final_scores.get(pid, 0))
        tracks = [pts for (p, _), pts in track.items() if p == pid]
        per_rival[pid] = {
            "name": names.get(pid, pid), "placement": results.get(pid, {}).get("placement"), "score": final_scores.get(pid),
            "delivered": results.get(pid, {}).get("delivered"), "on_time": results.get(pid, {}).get("onTime"),
            "claims_seen": len(taken), "claim_latency_median": statistics.median(lat) if lat else None,
            "claim_latency_p25": sorted(lat)[len(lat) // 4] if lat else None,
            "board_share": round(len(taken) / max(1, released), 3),
            "board_share_delivered": round((results.get(pid, {}).get("delivered") or 0) / max(1, released), 3),
            "endgame_claimed": len(end_taken), "endgame_not_delivered": len(end_undelivered),
            "end_penalty_orders": round(max(0, drop) / penalty, 1) if drop > 0 else 0,
            "truck_status": dict(status_ticks[pid]),
            "idle_share": round(status_ticks[pid].get("docked", 0) / max(1, sum(status_ticks[pid].values())), 3),
            "trucks": len(tracks),
        }

    ours_res = results.get(me, {})
    near_lost = [l for l in lost if l["dist_home"] <= NEAR]
    outcome = Counter(d["outcome"] for d in info.values())
    summary = {
        "file": os.path.basename(path), "stem": os.path.basename(path).replace(".jsonl.gz", ""),
        "town": ms.get("town"), "match_id": ms.get("match_id"), "started": ms.get("wall"), "ticks": len(ticks),
        "players": len(shops) or len(rivals) + 1, "me": me, "name": names.get(me, me),
        "placement": ours_res.get("placement"), "score": final_scores.get(me), "delivered": ours_res.get("delivered"),
        "on_time": ours_res.get("onTime"), "winner": (over or {}).get("results", [{}])[0].get("name") if over else None,
        "winner_score": (over or {}).get("results", [{}])[0].get("score") if over else None,
        "finished": over is not None, "end_reason": (over or {}).get("end_reason"),
        "rival_near_all_out": {"count": len(blind := [d for d in info.values() if d["outcome"] == "rival" and d.get("open_ticks")
                                                       and d["blind_ticks"] == d["open_ticks"] and mp.to(d["node"]).get(home, 1e9) <= NEAR]),
                               "reward": sum(d["reward"] or 0 for d in blind)},
        "orders": {"released": released, "mine": outcome["mine"], "rival": outcome["rival"], "expired": outcome["expired"],
                   "open_at_end": outcome["open_at_end"], "our_share": round(outcome["mine"] / max(1, released), 3)},
        "lost_claims": {"count": len(lost), "reward": sum(l["reward"] or 0 for l in lost),
                        "near": len(near_lost), "near_reward": sum(l["reward"] or 0 for l in near_lost),
                        "only_free_truck": sum(1 for l in lost if l["our_trucks"].get("docked", 0) + l["our_trucks"].get("returning", 0) <= 1),
                        "rival_faster": sum(1 for l in lost if l["rival_time"] is not None and l["ours"] is not None and l["rival_time"] < l["ours"])},
        "trucks": {"home_empty": round(truck_total["tom_hjemme"] / nt, 3), "waiting": round(truck_total["venter"] / nt, 3),
                   "driving": round(truck_total["driving"] / nt, 3), "returning": round(truck_total["returning"] / nt, 3),
                   "trips": trips, "orders_per_trip": round(sum(stops_per_trip) / max(1, trips), 2),
                   "single_order_trips": sum(1 for s in stops_per_trip if s <= 1)},
        "robots": {"wait_share": round(robot_wait / max(1, robot_actions), 3)},
        "rivals": per_rival,
    }
    stem = os.path.basename(path).replace(".jsonl.gz", "")
    folder = os.path.dirname(path)
    cli_path = next((c for c in (os.path.join(folder, stem + ".cli.txt"), os.path.join(folder, stem.split("_")[0] + ".cli.txt")) if os.path.exists(c)), "")
    cli = parse_cli(cli_path)
    if mres:
        me_r = next((x for x in mres.get("results", []) if x.get("id") == me), {})
        cli.update({k: me_r.get(v) for k, v in (("rating_before", "ratingBefore"), ("rating_after", "ratingAfter"), ("delta", "delta"))})
    summary["rating"] = {k: cli.get(k) for k in ("rating_before", "rating_after", "delta")}
    summary["cli_lines"] = cli["lines"][-8:]
    summary["findings"] = findings(summary, lost)

    # detaljer for dashboardet
    every = 2
    detail = {
        "summary": summary,
        "home": mp.coord.get(home), "shops": {pid: mp.coord.get(n) for pid, n in shops.items()},
        "names": names, "me": me,
        "roads": [[*mp.coord[a], *mp.coord[b]] for a, b, *_ in ms.get("edges", []) if a in mp.coord and b in mp.coord and a < b] if ms.get("edges") else [],
        "orders": [{k: d[k] for k in ("id", "reward", "released", "expires", "deadline", "items", "outcome", "gone", "by", "claimed", "done")}
                   | {"xy": mp.coord.get(d["node"]), "dist_home": round(mp.to(d["node"]).get(home, 1e9), 1), "guess": d.get("guess")}
                   for d in info.values()],
        "lost": lost,
        "tracks": {f"{pid}/{tid}": [[tk, round(x, 4), round(y, 4), s[0]] for tk, x, y, s in pts[::every]] for (pid, tid), pts in track.items()},
        "scores": [[r["tick"], r.get("scores") or {}] for r in ticks[::5]],
        "rush": [r["tick"] for r in ticks if r.get("rush")],
    }
    return summary, detail


def findings(s, lost):
    """De tre viktigste funnene, sortert etter hvor mange poeng de handler om."""
    out = []
    lc = s["lost_claims"]
    if lc["count"]:
        out.append((lc["reward"], f"Tapte {lc['count']} claim-kappløp verdt {lc['reward']} poeng; {lc['near']} av dem nær butikken "
                    f"({lc['near_reward']} poeng). Rivalen var raskere i {lc['rival_faster']} av dem."))
    hoard = sorted(((r["end_penalty_orders"], r["endgame_not_delivered"], r["name"]) for r in s["rivals"].values()), reverse=True)
    if hoard and (hoard[0][0] or hoard[0][1]):
        pen, nd, name = hoard[0]
        out.append((max(pen, nd) * 100, f"Mulig hamstring: {name} fikk trukket ≈{pen:g} ordrer à 50 ved slutten og tok {nd} ordrer de siste "
                    f"{ENDGAME} ticks uten at noen bil kjørte dit."))
    exp = s["orders"]["expired"]
    if exp:
        out.append((exp * 120, f"{exp} ordrer utløp uten at noen tok dem; vi tok {s['orders']['our_share']:.0%} av alle ordrene."))
    w = s["trucks"]["waiting"]
    if w:
        out.append((w * 20000, f"Bilene våre sto {w:.0%} av tiden i butikken og ventet på varer, {s['trucks']['home_empty']:.0%} hjemme uten ordrer; "
                    f"{s['trucks']['orders_per_trip']} ordrer per tur."))
    if s.get("winner_score") is not None and s.get("score") is not None and s["winner_score"] > s["score"]:
        out.append((s["winner_score"] - s["score"], f"Vinneren {s['winner']} fikk {s['winner_score'] - s['score']} poeng mer enn oss."))
    out.sort(key=lambda x: -x[0])
    return [text for _, text in out[:3]]


def write_summary_md(path, s):
    lines = [f"# {s['stem']}: {s['town']}, plass {s['placement']} av {s['players']}",
             "", f"Score {s['score']}, levert {s['delivered']} (i tide {s['on_time']}). Vinner: {s['winner']} med {s['winner_score']}."]
    r = s["rating"]
    if r.get("rating_after") is not None or r.get("delta") is not None:
        lines.append(f"Rating: {r.get('rating_before')} → {r.get('rating_after')} ({r.get('delta')}).")
    lines += ["", "Tre viktigste funn:"] + [f"{i + 1}. {f}" for i, f in enumerate(s["findings"])]
    open(path, "w").write("\n".join(lines) + "\n")
    return "\n".join(lines)


def trends(summaries):
    by_town = defaultdict(list)
    opponents = defaultdict(list)
    for s in sorted(summaries, key=lambda s: s["stem"]):
        by_town[s["town"]].append({"stem": s["stem"], "score": s["score"], "placement": s["placement"], "rating": s["rating"].get("rating_after")})
        for pid, r in s["rivals"].items():
            opponents[r["name"]].append({"stem": s["stem"], "town": s["town"], "score": r["score"], "placement": r["placement"],
                                         "latency": r["claim_latency_median"], "share": r["board_share"],
                                         "endgame_not_delivered": r["endgame_not_delivered"], "end_penalty_orders": r["end_penalty_orders"],
                                         "us": s["score"], "our_placement": s["placement"]})
    return {"by_town": by_town, "opponents": {k: v for k, v in opponents.items()}}


def rival_model(summaries):
    """Hvor raskt claimer rivalene typisk: tid fra ordren vises til den forsvinner, over alle kamper."""
    lat = [r["claim_latency_median"] for s in summaries for r in s["rivals"].values() if r["claim_latency_median"] is not None]
    hoard = [r["end_penalty_orders"] for s in summaries for r in s["rivals"].values()]
    return {"rivals": len(lat), "latency_median": statistics.median(lat) if lat else None,
            "latency_quartiles": statistics.quantiles(lat, n=4) if len(lat) >= 4 else None,
            "hoarders": sum(1 for h in hoard if h >= 3), "rival_matches": len(hoard)}


def run(folder, out_dir, only_last=False, quiet=False):
    paths = sorted(glob.glob(os.path.join(folder, "*.jsonl.gz")))
    if only_last:
        paths = paths[-1:]
    os.makedirs(out_dir, exist_ok=True)
    summaries = []
    for path in sorted(glob.glob(os.path.join(folder, "*.jsonl.gz"))):
        cached = os.path.join(out_dir, os.path.basename(path).replace(".jsonl.gz", ".json"))
        if path not in paths and os.path.exists(cached) and os.path.getmtime(cached) >= os.path.getmtime(path):
            summaries.append(json.load(open(cached))["summary"])
            continue
        got = analyse(path)
        if got is None:
            continue
        summary, detail = got
        json.dump(detail, open(cached, "w"), separators=(",", ":"))
        text = write_summary_md(path.replace(".jsonl.gz", ".summary.md"), summary)
        summaries.append(summary)
        if not quiet and path in paths:
            print(text + "\n")
    index = {"matches": sorted(summaries, key=lambda s: s["stem"]), "trends": trends(summaries), "rival_model": rival_model(summaries),
             "near_ticks": NEAR, "endgame_ticks": ENDGAME}
    json.dump(index, open(os.path.join(out_dir, "index.json"), "w"), separators=(",", ":"))
    return index


def selftest(seed=1, town="oslo", ticks=600, mix=3, crowd=7):
    """Spiller en kamp i simulatoren med logg, og sjekker gjetningene mot fasiten fra motoren."""
    import tempfile
    os.environ.setdefault("GB_DETERMINISTIC", "1")
    from sim.runner import load_bot, run_match
    folder = tempfile.mkdtemp(prefix="ranklog-")
    bot = load_bot(os.path.join(ROOT, "ai.py"))
    rival = load_bot(os.path.join(ROOT, "bots", "frozen_v5b.py"))
    print(f"selvtest: {town}, seed {seed}, {ticks} runder, rivaler {mix} reference + {crowd - mix} bots/frozen_v5b.py", flush=True)
    log = ranklog.Logger(folder=folder, stamp="selftest", enabled=True)
    truth = {}
    import sim.runner as runner
    original = runner.simulation.step

    def step(state, batch):   # fasit: hvem som faktisk claimet hver ordre
        new = original(state, batch)
        for o in new["orders"].values():
            if o.get("by") and o["id"] not in truth:
                truth[o["id"]] = o["by"]
        return new
    runner.simulation.step = step
    try:
        run_match(bot, seed, town, ticks=ticks, opponents=crowd, rival_class=rival, reference_rivals=mix, log=log)
    finally:
        runner.simulation.step = original
    json.dump(truth, open(os.path.join(folder, "truth.json"), "w"))
    summary, detail = analyse(log.path)
    rival_orders = [o for o in detail["orders"] if o["outcome"] == "rival"]
    right = Counter((o["guess"], o["by"] == truth.get(o["id"])) for o in rival_orders)
    print(f"logg {os.path.getsize(log.path) / 1e6:.2f} MB, {len(rival_orders)} ordrer tatt av rivaler")
    for guess in ("levert", "nærmest"):
        n = right[(guess, True)] + right[(guess, False)]
        if n:
            print(f"  gjettet fra {guess}: {right[(guess, True)]}/{n} riktig rival")
    wrong_outcome = sum(1 for o in detail["orders"] if (o["outcome"] == "rival") != (truth.get(o["id"]) not in (None, summary["me"])) and o["outcome"] != "mine")
    print(f"  utfall rival/utløpt feil klassifisert: {wrong_outcome}")
    print(write_summary_md(os.path.join(folder, "selftest.summary.md"), summary))
    print(f"logg og fasit: {folder}")
    return folder


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dir", default=os.path.join(ROOT, "logs", "ranked"))
    p.add_argument("--out", default=os.path.join(ROOT, "results", "ranked"))
    p.add_argument("--last", action="store_true", help="skriv bare ut oppsummeringen av siste kamp")
    p.add_argument("--selftest", action="store_true", help="test loggen og gjetningene i simulatoren")
    p.add_argument("--ticks", type=int, default=600)
    a = p.parse_args()
    if a.selftest:
        selftest(ticks=a.ticks)
        return
    index = run(a.dir, a.out, only_last=a.last)
    if not index["matches"]:
        print(f"Ingen logger i {a.dir} ennå.")
    else:
        m = index["rival_model"]
        print(f"{len(index['matches'])} kamper. Rivalmodell: median tid fra ordre vises til claim {m['latency_median']} ticks; "
              f"{m['hoarders']} av {m['rival_matches']} rival-kamper med ≥3 ordrer trukket ved slutten.")


if __name__ == "__main__":
    main()
