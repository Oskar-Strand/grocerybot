#!/usr/bin/env python3
"""Kjører ranked-boten med kamplogg (ranklog.py). Standard er v6 (ai.py, samme bot som bots/v6.py); v4 ligger klar som reserve.

    grocerybot ranked -- python3 -u play_logged.py          (./ranked.sh gjør dette)
    GB_BOT=v4 ./ranked.sh                                   reserve: v4 (bots/frozen_v4.py)
    grocerybot practice --town oslo -- python3 -u play_logged.py

Hovedløkken er den samme som ai.main(). Loggen får hver linje først etter at svaret er sendt,
og pakkes ut i en egen tråd. Feiler loggen, spiller boten videre som før. Versjonsnavnet står i
kamploggens match_start ("bot").

Ny tilkobling midt i kampen: serveren sender match_start på nytt. Er det samme plass (you, home, ticks),
spiller den samme boten videre med det den vet; ellers startes en ny bot.
"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
BOTS = {"v6": "ai.py", "v4": "bots/frozen_v4.py"}
VERSION = os.environ.get("GB_BOT", "v6")
if VERSION not in BOTS:
    print(f"play_logged: ukjent GB_BOT={VERSION!r}, bruker v6", file=sys.stderr, flush=True)
    VERSION = "v6"


def load(version):
    path = os.path.join(HERE, BOTS[version])
    spec = importlib.util.spec_from_file_location(f"ranked_{version}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Bot


Bot = load(VERSION)
print(f"play_logged: bot {VERSION} ({BOTS[VERSION]})", file=sys.stderr, flush=True)

try:
    import ranklog
    log = ranklog.Logger(version=VERSION)
except Exception as error:   # loggen må aldri stoppe boten
    print(f"play_logged: ingen logg ({error!r})", file=sys.stderr, flush=True)
    log = None


def note(kind, line):
    if log is None:
        return
    try:
        (log.incoming if kind == "in" else log.outgoing)(line)
    except Exception:
        pass


def seat(message):
    return message.get("you"), message.get("home"), message.get("ticks")


def main():
    bot, current = None, None
    greeted = False
    try:
        for line in sys.stdin:
            try:
                message = json.loads(line)
            except ValueError:
                print(f"play_logged: hopper over linje som ikke er JSON ({line[:80]!r})", file=sys.stderr, flush=True)
                continue
            kind = message.get("type")
            if kind == "match_start":
                if bot is None or seat(message) != current:
                    bot, current = Bot(message), seat(message)
                else:
                    print("play_logged: ny tilkobling, samme bot spiller videre", file=sys.stderr, flush=True)
                note("in", line)
            elif kind == "state" and bot is not None:
                reply = {"tick": message["tick"], "actions": bot.actions(message)}
                if message.get("chat_open") and not greeted:
                    reply["chat"] = "Good luck, fleets!"
                    greeted = True
                out = json.dumps(reply)
                print(out, flush=True)
                note("in", line)
                note("out", out)
            elif kind == "game_over":
                note("in", line)
                break
            else:
                note("in", line)
    finally:
        if log is not None:
            log.close()
            if log.path:
                print(f"Kamplogg: {log.path}", file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
