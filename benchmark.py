#!/usr/bin/env python3
"""Kjør en bot på N seeds per kart og lagre resultatene i results/.

  python3 benchmark.py --name v2-routes --seeds 1-8
  python3 benchmark.py --bot bots/v1_fleet.py --name v1-fleet --seeds 1-8
  python3 benchmark.py --name forsok --seeds 1-8 --compare v2-routes --towns kongsberg,oslo
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
import json
import os
from pathlib import Path
import re
from statistics import mean, stdev
import time

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def parse_seeds(text):
    seeds = []
    for part in text.split(","):
        first, _, last = part.partition("-")
        seeds += range(int(first), int(last or first) + 1)
    return sorted(set(seeds))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".part")
    partial.write_text(json.dumps(value, separators=(",", ":")))
    partial.replace(path)


def play(job):
    from sim.runner import load_bot, run_match
    bot, run_id, town, seed, options, record = job
    result, replay = run_match(load_bot(bot), seed, town, record=record, **options)
    if replay:
        name = f"replays/{run_id}_{town}_{seed}.json"
        write(RESULTS / name, replay)
        result["replay"] = name
    return result


def index():
    """Rebuild results/index.json, the list of runs the dashboard starts from."""
    rows = []
    for path in sorted((RESULTS / "runs").glob("*.json")):
        run = json.loads(path.read_text())
        rows.append({"file": f"runs/{path.name}", **{k: run[k] for k in ("id", "version", "time", "engine")}})
    rows.sort(key=lambda r: r["time"])
    write(RESULTS / "index.json", rows)
    return rows


def find(version):
    """The newest saved run with this version name."""
    matches = [r for r in index() if r["version"] == version]
    if not matches:
        raise SystemExit(f"Fant ingen lagret versjon {version!r} i results/.")
    return json.loads((RESULTS / matches[-1]["file"]).read_text())


def bottlenecks(matches):
    """Places where points go, largest first. Exact for lateness and undelivered orders; the
    truck rows value a truck-tick at this bot's own average points per truck-tick."""
    avg = lambda get: mean(get(m) for m in matches)
    score = max(0, avg(lambda m: m["score"]))
    rows = [
        (avg(lambda m: m["lost"]["late"]), f"Sene leveringer: {avg(lambda m: m['orders']['late']):.1f} av {avg(lambda m: m['orders']['delivered']):.0f} per kamp"),
        (avg(lambda m: m["lost"]["undelivered"]), f"Tatte ordrer som aldri ble levert: {avg(lambda m: m['orders']['undelivered']):.1f} per kamp"),
        (avg(lambda m: m["lost"]["expired"]), f"Ordrer som utløp uten at noen tok dem: {avg(lambda m: m['orders']['expired']):.1f} per kamp"),
        (score * avg(lambda m: m["truck_share"]["loading"]), f"Lastebiler som venter på plukking og lasting: {100 * avg(lambda m: m['truck_share']['loading']):.1f} % av biltiden (anslag)"),
        (score * avg(lambda m: m["truck_share"]["empty_with_orders"]), f"Tomme biler i butikken mens ordrer er åpne: {100 * avg(lambda m: m['truck_share']['empty_with_orders']):.1f} % av biltiden (anslag)"),
        (score * avg(lambda m: m["time"]["over"] / m["ticks"]), f"Runder over tidsgrensen: {avg(lambda m: m['time']['over']):.1f} per kamp (anslag)"),
    ]
    return [{"points": round(points), "text": text} for points, text in sorted(rows, reverse=True)[:3] if points >= 1]


def by_town(run):
    towns = {}
    for m in run["matches"]:
        towns.setdefault(m["town"], []).append(m)
    return towns


def report(run, previous=None):
    print(f"\n{run['version']}  ({run['time']}, {run['engine']})")
    print(f"{'kart':<12}{'kamper':>7}{'snitt':>9}{'std.avvik':>11}{'levert':>8}{'sene':>6}{'ms snitt/p95/maks':>22}")
    for town, matches in by_town(run).items():
        scores = [m["score"] for m in matches]
        clock = f"{mean(m['time']['mean'] for m in matches):.0f}/{mean(m['time']['p95'] for m in matches):.0f}/{max(m['time']['max'] for m in matches):.0f}"
        print(f"{town:<12}{len(scores):>7}{mean(scores):>9.0f}{stdev(scores) if len(scores) > 1 else 0:>11.0f}"
              f"{mean(m['orders']['delivered'] for m in matches):>8.1f}{mean(m['orders']['late'] for m in matches):>6.1f}{clock:>22}")
    share = lambda key: 100 * mean(m["robot_share"][key] for m in run["matches"])
    waste = lambda key: mean(m["wasted"][key] for m in run["matches"])
    print(f"Roboter: {share('work'):.0f} % arbeider, {share('idle'):.0f} % uten oppgave, {share('truck'):.0f} % venter på bil, {share('blocked'):.1f} % blokkert.")
    print(f"Bortkastet per kamp: {waste('rejected'):.1f} avviste handlinger, {waste('backtrack'):.0f} steg rett tilbake.")
    print("Tre største flaskehalser (poeng per kamp):")
    for i, row in enumerate(run["bottlenecks"], 1):
        print(f"  {i}. ~{row['points']}: {row['text']}")
    if previous:
        old = {(m["town"], m["seed"]): m["score"] for m in previous["matches"]}
        pairs = [m["score"] - old[key] for m in run["matches"] if (key := (m["town"], m["seed"])) in old]
        if not pairs:
            print(f"Ingen felles seeds med {previous['version']}.")
            return
        error = stdev(pairs) / len(pairs) ** .5 if len(pairs) > 1 else float("inf")
        verdict = "bedre" if mean(pairs) > 2 * error else "dårligere" if mean(pairs) < -2 * error else "ikke tydelig forskjell"
        print(f"Mot {previous['version']} på {len(pairs)} felles seeds: {mean(pairs):+.0f} i snitt (±{2 * error:.0f}), "
              f"bedre på {sum(p > 0 for p in pairs)}. Vurdering: {verdict}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bot", default="ai.py", help="botfil (standard: ai.py)")
    parser.add_argument("--name", required=True, help="versjonsnavn, f.eks. v3-auksjon")
    parser.add_argument("--seeds", type=parse_seeds, default=parse_seeds("1-8"))
    parser.add_argument("--towns", default="kongsberg", help="kommaliste over kart")
    parser.add_argument("--ticks", type=int)
    parser.add_argument("--opponents", type=int, default=0, help="antall referanseboter i samme kamp")
    parser.add_argument("--replays", type=parse_seeds, help="seeds som lagres som replay (standard: den første)")
    parser.add_argument("--compare", help="versjonsnavn å sammenligne med")
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    args = parser.parse_args()
    if not re.fullmatch(r"[\w.-]+", args.name):
        parser.error("--name kan bare ha bokstaver, tall, punktum, bindestrek og understrek")
    from sim.engine import ENGINE_VERSION, require_town
    towns = args.towns.split(",")
    for town in towns:
        require_town(town)
    previous = find(args.compare) if args.compare else None
    now = datetime.now().astimezone()
    run_id = f"{now:%Y%m%d-%H%M%S}_{args.name}"
    options = {"ticks": args.ticks, "opponents": args.opponents}
    keep = args.replays or args.seeds[:1]
    jobs = [(args.bot, run_id, town, seed, options, seed in keep) for town in towns for seed in args.seeds]
    began = time.perf_counter()
    with ProcessPoolExecutor(min(args.jobs, len(jobs))) as pool:
        matches = list(pool.map(play, jobs))
    shop = [m.pop("shop") for m in matches][0]  # the same layout in every town
    run = {"id": run_id, "version": args.name, "time": now.isoformat(timespec="seconds"), "bot": args.bot, "engine": ENGINE_VERSION,
           "shop": shop, "matches": matches, "bottlenecks": bottlenecks(matches)}
    write(RESULTS / "runs" / f"{run_id}.json", run)
    from sim.runner import road_lines
    for town in towns:
        if not (RESULTS / "maps" / f"{town}.json").exists():
            write(RESULTS / "maps" / f"{town}.json", road_lines(town))
    index()
    report(run, previous)
    print(f"Lagret results/runs/{run_id}.json på {time.perf_counter() - began:.0f} s. Se dashboardet: python3 serve.py")


if __name__ == "__main__":
    main()
