# Grocery Bot v2

En bot til [Grocery Bot](https://grocerybot.no) (NM i AI). Den styrer 20 butikkroboter og 5 lastebiler
gjennom en hel kamp. Reglene er oppsummert i [RULES.md](RULES.md).

## Kom i gang

Krever Python 3.11 eller nyere, og den offisielle klienten. Ingen andre pakker.

```sh
curl -fsSL https://grocerybot.no/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
```

| Oppgave | Kommando |
|---|---|
| Mål en versjon på seed 1–8 | `python3 benchmark.py --name min-versjon --seeds 1-8` |
| Sammenlign med en tidligere versjon | `python3 benchmark.py --name ny --seeds 1-8 --compare min-versjon` |
| Åpne dashboardet | `python3 serve.py` |
| Kjør testene | `python3 -m unittest` |
| Spill mot serveren | `grocerybot play --url "..."` (fra et rom på grocerybot.no) |

Andre byer må lastes ned én gang: `grocerybot practice --town oslo --ticks 1`.

## Oppbygning

| Fil | Innhold |
|---|---|
| `ai.py` | Boten som spiller. Samme fil brukes lokalt og mot serveren |
| `bots/` | Tidligere versjoner, til sammenligning |
| `sim/` | Lokal simulator som driver den offisielle spillmotoren direkte |
| `benchmark.py` | Kjører mange seeds parallelt og lagrer i `results/` |
| `EXPERIMENTS.md` | Endringer som er prøvd, med målt effekt |
| `dashboard/`, `serve.py` | Dashboard med sammenligning, effektivitet, replay og varmekart |

En bot er en klasse `Bot(match_start)` med `actions(state)`. Simulatoren kaller den direkte.
`grocerybot play` starter `ai.py` som egen prosess og tar seg av WebSocket-forbindelsen.

Simulatoren bruker motoren fra den installerte klienten, så reglene er alltid de ekte.
`tests/test_sim.py` sjekker at scoren er lik den offisielle, runde for runde.

Kartdata: © OpenStreetMap contributors (ODbL).

## Lisens

Koden er lisensiert under MIT, se [LICENSE](LICENSE).
