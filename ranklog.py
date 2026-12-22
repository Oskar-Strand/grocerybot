"""Kamplogg for ranked, practice og simulatoren: én fil per kamp, logs/ranked/<tidspunkt>_<by>.jsonl.gz.

Boten gir loggeren hver rå linje den leser fra stdin og hvert svar den sender (strenger, ingen kopiering).
En egen tråd pakker dem ut, plukker feltene vi trenger og skriver gzip i biter, så svartiden ikke påvirkes.
Ingen miljøvariabler skrives, og felt med navn som token/key/secret/auth fjernes før noe skrives.

    GB_LOG=0          slår loggen av
    GB_LOG_DIR=mappe  annen mappe (standard logs/ranked ved siden av ai.py)
    GB_LOG_STAMP=x    tidspunkt brukt i filnavnet (ranked.sh setter det, så CLI-loggen får samme navn)
"""
import gzip
import json
import os
import queue
import re
import sys
import threading
import time

SECRET = re.compile(r"token|key|secret|auth|password|seat", re.I)
STATIC = ("node", "reward", "released_tick", "expires_tick", "deadline_tick", "items_required", "distance", "drive_metres", "drive_seconds", "direct_seconds")   # skrives én gang per ordre
FLUSH_EVERY = 25   # ticks mellom hver skriving til disk (en avbrutt kamp mister høyst så mye)


def scrub(value):
    """Fjerner alt som kan være en hemmelighet, rekursivt."""
    if isinstance(value, dict):
        return {k: scrub(v) for k, v in value.items() if not SECRET.search(str(k))}
    if isinstance(value, list):
        return [scrub(v) for v in value]
    return value


class Logger:
    def __init__(self, folder=None, stamp=None, enabled=None, version=None):
        self.version = version   # botens versjonsnavn, skrives i match_start (f.eks. "v6")
        self.enabled = os.environ.get("GB_LOG", "1") != "0" if enabled is None else enabled
        self.folder = folder or os.environ.get("GB_LOG_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "ranked")
        self.stamp = stamp or os.environ.get("GB_LOG_STAMP") or time.strftime("%Y%m%d-%H%M%S")
        self.path = None
        self.queue = queue.Queue()
        self.thread = None
        self.error = None

    # --- kalles fra botens hovedløkke: bare køing, ingen arbeid ---
    def incoming(self, line):
        if self.enabled:
            self._start()
            self.queue.put(("in", line, time.time()))

    def outgoing(self, line):
        if self.enabled and self.thread:
            self.queue.put(("out", line, None))

    def close(self, timeout=10):
        """Venter på at alt er skrevet. Kalles etter game_over, når ingen frist gjelder."""
        if self.thread:
            self.queue.put(None)
            self.thread.join(timeout)
            self.thread = None

    # --- skrivetråden ---
    def _start(self):
        if self.thread is None:
            self.thread = threading.Thread(target=self._run, name="ranklog", daemon=True)
            self.thread.start()

    def _run(self):
        buffer, since, last_tick = [], 0, None
        self.static_seen, self.traffic, self.events = set(), None, None
        try:
            while True:
                item = self.queue.get()
                if item is None:
                    break
                kind, line, wall = item
                try:
                    message = json.loads(line)
                except ValueError:
                    continue
                if kind == "out":
                    if buffer and buffer[-1].get("type") == "tick" and message.get("tick") == buffer[-1].get("tick"):
                        buffer[-1]["actions"] = message.get("actions", [])
                    continue
                record = self._record(message, wall)
                if record is None:
                    continue
                if since >= FLUSH_EVERY:   # skrives før neste post, så svaret til forrige tick rakk å bli lagt til
                    self._write(buffer)
                    buffer, since = [], 0
                buffer.append(record)
                since += 1
                if record["type"] in ("game_over", "match_results"):   # sluttresultatet skrives med en gang
                    self._write(buffer)
                    buffer, since = [], 0
        except Exception as error:   # loggen må aldri ta ned boten
            self.error = error
            print(f"ranklog: {error!r}", file=sys.stderr, flush=True)
        finally:
            try:
                self._write(buffer)
            except Exception:
                pass

    def _write(self, records):
        if not records:
            return
        if self.path is None:
            os.makedirs(self.folder, exist_ok=True)
            town = re.sub(r"[^a-z0-9_-]", "", str(getattr(self, "town", "ukjent")).lower()) or "ukjent"
            base = os.path.join(self.folder, f"{self.stamp}_{town}")
            path, n = base + ".jsonl.gz", 1
            while os.path.exists(path):
                n += 1
                path = f"{base}-{n}.jsonl.gz"
            self.path = path
        with gzip.open(self.path, "at", encoding="utf-8") as f:   # hver skriving blir et eget gzip-ledd, filen er gyldig etter hver
            for r in records:
                f.write(json.dumps(r, separators=(",", ":")) + "\n")

    def _record(self, m, wall):
        kind = m.get("type")
        if kind == "match_start":
            self.me = m.get("you")
            town = m.get("town")
            self.town = town.get("id") or town.get("name") if isinstance(town, dict) else town
            shop = m.get("shop") or {}
            keep = {k: m.get(k) for k in ("you", "home", "shops", "players", "player_names", "rules", "match_id", "mode", "room", "seed", "ticks", "engine_version", "protocol") if k in m}
            keep["town"] = self.town
            keep["shop"] = {k: shop.get(k) for k in ("grid", "bays", "spawn", "items") if k in shop}
            graph = m.get("map") or {}
            nodes = graph.get("nodes") if isinstance(graph, dict) else None
            edges = graph.get("edges") if isinstance(graph, dict) else None
            if nodes:
                keep["nodes"] = [[n[0], round(n[1], 5), round(n[2], 5)] for n in nodes]
            if edges:
                keep["edges"] = [[e[0], e[1], round(e[2], 1), e[3]] for e in edges]
                keep["calibration"] = (graph.get("town") or {}).get("calibration", {}).get("car_calibration")
                self.edge_index = {(e[0], e[1]): i for i, e in enumerate(edges)}
            keep["fields"] = sorted(m.keys())
            if self.version:
                keep["bot"] = self.version
            return {"type": "match_start", "wall": wall, **scrub(keep)}
        if kind == "state":
            tick = m.get("tick")
            r = {"type": "tick", "tick": tick, "rush": m.get("rush_hour"), "clock": m.get("clock"), "scores": m.get("scores"),
                 "wall": round(wall, 3)}
            trucks = []
            for t in m.get("trucks", []):
                row = {"id": t.get("id"), "o": t.get("owner"), "s": t.get("status"), "n": t.get("node"),
                       "c": [round(x, 4) for x in t["coordinate"]] if t.get("coordinate") else None}
                if t.get("owner") == self.me:
                    row.update(q=t.get("queue"), cargo=t.get("cargo"), stops=t.get("stops"), e=t.get("edge"), p=t.get("progress"))
                trucks.append(row)
            r["trucks"] = trucks
            r["bots"] = [[b.get("id"), b.get("position"), b.get("inventory")] for b in m.get("bots", [])]
            orders = []
            for o in m.get("orders", []):
                row = {"id": o.get("id"), "s": o.get("status"), "by": o.get("by"), "truck": o.get("truck"),
                       "ready": o.get("ready_at_tick"), "got": len(o.get("items_delivered") or ())}
                if o.get("id") not in self.static_seen:
                    self.static_seen.add(o.get("id"))
                    row.update({k: o.get(k) for k in STATIC})
                orders.append(row)
            r["orders"] = orders
            traffic = (m.get("traffic") or {}).get("slow_edges")
            if traffic != self.traffic:   # bare når feltet endrer seg, som [kantnummer i edges, fart i prosent]
                self.traffic = traffic
                index = getattr(self, "edge_index", {})
                r["slow"] = [[index.get((a, b), -1), round(100 * f)] for a, b, f in traffic or ()]
            events = m.get("events")
            if events != self.events:
                r["events"] = self.events = events
            if m.get("rejected"):
                r["rejected"] = m["rejected"]
            if m.get("game") and isinstance(m["game"], dict) and m["game"].get("report"):
                r["report"] = scrub(m["game"]["report"])
            if m.get("end_reason"):
                r["end_reason"] = m["end_reason"]
            return r
        if kind == "game_over":   # bare sluttresultatet; resten av staten står i siste tick
            keep = ("tick", "results", "scores", "score", "orders_completed", "end_reason", "report", "game")
            return {"type": kind, "wall": wall, **scrub({k: m[k] for k in keep if k in m})}
        if kind in ("match_results", "report", "result"):
            return {"type": kind, "wall": wall, **scrub({k: v for k, v in m.items() if k != "type"})}
        return {"type": "other", "kind": kind, "wall": wall}


def read(path):
    """Leser en logg (også en avbrutt en) til en liste med poster."""
    out = []
    with gzip.open(path, "rt", encoding="utf-8") as f:
        try:
            for line in f:
                out.append(json.loads(line))
        except (EOFError, OSError, ValueError):
            pass   # siste bit ble ikke ferdig skrevet
    return out


_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b[()][A-Z0-9]|\x1b[=>]")
_ART = re.compile(r"^[▀▄█▪─━│┃═║╔╗╚╝\s]+|[║\s]+$")
_LIVE = re.compile(r"^(Game starts in|· Lobby\s+\d+ bots checked in|tick\s+\d+/\d+\s|tick\s+\d+\s+[✓✗]|shop\s+[·▶]|Live\b|\d+\s+\S.*[█░]|GROCERY BOT\s)")


def clean_cli(text):
    """Klientens skjermopptak uten nedtelling, fremdriftslinjer og gjentatte skjermbilder: bare linjene som sier noe."""
    out, seen = [], set()
    for line in re.split(r"[\r\n]+", _ANSI.sub("", text)):
        line = _ART.sub("", line.strip()).strip()
        if not line or not re.search(r"[A-Za-z0-9]", line) or _LIVE.match(line) or line in seen:
            continue
        seen.add(line)
        out.append(line)
    return "\n".join(out) + "\n"
