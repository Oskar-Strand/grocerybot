#!/usr/bin/env python3
"""Nøkkeltall per by: kartet, ordrene og (hvis de finnes) resultatene fra en kjøring. Lagres i results/town_stats.json.

  python3 town_stats.py --run v4-c3
"""
import argparse, glob, json, math, random
from pathlib import Path
from statistics import mean

from sim.engine import towns, simulation, require_town

MAIN = {"motorway", "trunk", "primary", "secondary", "trunk_link", "primary_link", "secondary_link"}


def metres(a, b):
    (la, lo), (lb, lq) = a, b
    return 111_000 * math.hypot(lb - la, (lq - lo) * math.cos(math.radians(la)))


def town_stats(town, seeds=(1, 2, 3)):
    require_town(town)
    data = towns.town_map(town)
    nodes, edges = data["nodes"], data["edges"]
    length = sum(e[2] for e in edges)
    out = {
        "nodes": len(nodes), "edges": len(edges),
        "mean_degree": round(len(edges) / len(nodes), 2),
        "main_road_share": round(sum(e[2] for e in edges if e[4] in MAIN) / length, 3),
        "mean_speed_limit": round(sum(e[3] * e[2] for e in edges) / length, 1),
        "mean_edge_m": round(length / len(edges), 1),
        "signals_per_km": round(1000 * len(data.get("signals", [])) / (length / 1000) / 1000, 2),
    }
    gaps, drives = [], []
    for seed in seeds:
        state = simulation.create_match(seed=seed, players=[{"id": "you", "name": "You"}], difficulty="medium", ticks=600, town=town)
        orders = list(state["orders"].values())
        # orders released later are made when the stream runs; sample the opening board plus a short run
        points = [tuple(o["address"]["coordinates"][::-1]) for o in orders]
        drives += [o["drive_metres"] for o in simulation.observe(state, "you")["orders"]]
        rng = random.Random(seed)
        gaps += [metres(*rng.sample(points, 2)) for _ in range(200)] if len(points) > 1 else []
    out["mean_order_gap_m"] = round(mean(gaps))
    out["mean_distance_to_shop_m"] = round(mean(drives))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", help="versjonsnavn å hente leveringer og tapte claims fra")
    args = parser.parse_args()
    stats = {t: town_stats(t) for t in towns.town_ids()}
    if args.run:
        path = sorted(glob.glob(f"results/runs/*_{args.run}.json"))[-1]
        by = {}
        for m in json.load(open(path))["matches"]:
            by.setdefault(m["town"], []).append(m)
        for town, ms in by.items():
            stats[town].update(score=round(mean(m["score"] for m in ms)), delivered=round(mean(m["orders"]["delivered"] for m in ms), 1),
                               lost_claims=round(mean(m["wasted"]["contested"] for m in ms), 1), orders_per_trip=round(mean(m["orders_per_trip"] for m in ms), 2),
                               road_ticks_per_delivery=round(sum(m["rush"]["road_ticks"] + m["rush"]["other_road_ticks"] for m in ms) / sum(m["orders"]["delivered"] for m in ms), 1))
        stats["_run"] = args.run
    Path("results").mkdir(exist_ok=True)
    Path("results/town_stats.json").write_text(json.dumps(stats, indent=1, ensure_ascii=False))
    cols = ["nodes", "edges", "mean_degree", "main_road_share", "mean_order_gap_m", "mean_distance_to_shop_m", "score", "delivered", "lost_claims", "orders_per_trip", "road_ticks_per_delivery"]
    print(f"{'by':<11}" + "".join(f"{c[:12]:>13}" for c in cols))
    for town, s in stats.items():
        if town.startswith("_"): continue
        print(f"{town:<11}" + "".join(f"{s.get(c, '-')!s:>13}" for c in cols))


if __name__ == "__main__":
    main()
