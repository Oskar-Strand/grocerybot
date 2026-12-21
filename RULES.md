# Regler for Grocery Bot v2

Oppsummert fra kildene under, lest 21. desember 2026. `BOT_PROTOCOL.md` er fasit ved tvil.

- <https://grocerybot.no/how-to-play> og <https://grocerybot.no/BOT_PROTOCOL.md> (identisk med filen her)
- MCP-serveren <https://mcp-docs.ainm.no/mcp>, de fem `challenge://game/*`-sidene
- Spillmotoren `grocerybot-v2.11`, som følger med den installerte klienten

## To ulike spill

MCP-serveren beskriver **v1**, oppvarmingen til NM i AI. grocerybot.no kjører **v2**. Dette repoet er for v2.

| | v1 (MCP-serveren) | v2 (grocerybot.no, dette repoet) |
|---|---|---|
| Mål | Lever varer til `drop_off` | Kjør ordrer hjem til kunder med lastebil |
| Flåte | 1–20 roboter, ingen lastebiler | 20 roboter og 5 lastebiler |
| Poeng | +1 per vare, **+5 per fullført ordre** | 100 + 20 per km per levert ordre, **ingen ordrebonus** |
| Ordrer | Én aktiv og én synlig om gangen | Mange åpne, delt mellom alle spillere |
| Handlinger | 1 per robot per runde | 2 per robot per runde |
| Lengde og svartid | 300 runder (500 på nightmare), 2 s | 600 runder, 0,75–1 s |
| Frakobling | Spillet er over | Kan koble til igjen, spillet går videre |

## Kampen

- 600 runder («ticks»), én i sekundet. Hver runde er 20 sekunder spilltid. Klokken går fra 06:00 til 23:00.
- Samme kart, seed og handlinger gir alltid samme kamp.
- Rangerte kamper er alltid `medium`, i en tilfeldig by: Bergen, Bodø, Grimstad, Molde, Oslo, Tromsø eller Trondheim. Lokal standard er Kongsberg.

## Tilstandsformat

JSON, én melding per linje: `match_start` én gang, så `state` hver runde, til slutt `game_over`.

- `match_start`: `you`, `rules`, `map` (noder, rettede veier, lyskryss), `shop` (rutenett, hyller, lasteplasser), `home`, `ticks`.
- `state`: `tick`, `bots` (`id`, `position`, `inventory`), `trucks` (`status`, `node`, `edge`, `queue`, `cargo`, `stops`, `route`), `orders`, `traffic.slow_edges`, `events` (stengte veier), `rejected`, `action_status`, `response_ms`.
- Ordre: `items_required`, `items_delivered`, `ready_at_tick`, `reward`, `deadline_tick`, `released_tick`, `expires_tick`, `drive_metres`, `status`.
- Origo er øverst til venstre, x mot høyre og y nedover.
- Motstanderes last, ordrer og ruter er skjult. Posisjonen til bilene deres er synlig.

Svar: `{"tick": N, "actions": [...]}`, eventuelt med `plan` for inntil 10 runder framover.

## Gyldige handlinger

| Robot | Virkning |
|---|---|
| `move_up/down/left/right` | Ett steg |
| `pick_up` + `item_id` | Plukk fra en hylle ved siden av. Maks 3 varer per robot, ubegrenset lager |
| `load` (+ `truck`) | Fra en lasteplass ved en parkert bil. Varene går til bilens ordrer i kørekkefølge |
| `wait` | Stå stille |

| Lastebil | Virkning |
|---|---|
| `claim` | Ta en åpen ordre når bilen er parkert eller på vei hjem. Maks 5 per bil |
| `unassign` | Gi fra deg en ordre før lasting har startet. Koster 5 poeng |
| `dispatch` + `stops` | Kjør med 1–5 ferdiglastede ordrer i valgt rekkefølge |
| `route` + `path` | Egen rute til neste stopp. Uten den: korteste vei i meter, uansett trafikk |
| `return` | Kjør hjem |

Maks 80 handlinger per runde. Når alle varene i en ordre er lastet, tar det 30 sekunder spilltid (2 runder) før den kan kjøres.

## Kollisjoner

- To roboter kan ikke stå i samme celle, unntatt startcellen. Vegger og hyller blokkerer.
- Runden har to omganger. I hver omgang handler robotene i ID-rekkefølge, så en robot kan gå inn i en celle en robot med **lavere** ID nettopp forlot, men ikke omvendt.
- Et avvist steg gir ingen straff, men robotens handling er tapt. Lastebiler kolliderer ikke.

## Poeng

- Levert ordre: `100 + floor(20 × km)`, målt som korteste vei fra den nærmeste butikken blant spillerne.
- Frist: `utgitt + 8 + 30 + 3 × antall varer + kjøretillegg`. Den blir ikke senere av at du venter med å ta ordren.
- Hver hele 8. runde for sent trekker 5 prosentpoeng.
- Levering i rushtiden (07–09 og 15–17) gir 20 % ekstra, men veiene er tregere.
- Ordre du har tatt, men ikke levert ved slutt: −50. Åpne ordrer utløper etter 45 runder.
- Nye ordrer: 0,055 per bil i kampen per runde, altså ca. 165 i en solokamp i tillegg til de 10 første.

## Tidsgrenser

- `response_ms` i hver melding: normalt 1000 ms, aldri under 750 ms.
- For sent svar: ingen handlinger den runden, med mindre en `plan` ligger i kø.
- Maks 10 meldinger i sekundet.

## Vanskelighetsgrader

Endrer bare trafikken. Kart, flåte og ordrer er like.

| Nivå | Kø | Treg vei | Kø i rush | Treg i rush | Fart i rush | Ny trafikk hver |
|---|---|---|---|---|---|---|
| easy | 1 % | 3 % | 3 % | 8 % | 0,90 | 30 runder |
| **medium** | 4 % | 12 % | 10 % | 22 % | 0,78 | 20 runder |
| hard | 8 % | 15 % | 18 % | 27 % | 0,65 | 15 runder |
| expert | 13 % | 20 % | 24 % | 30 % | 0,60 | 10 runder |
| nightmare | 20 % | 25 % | 32 % | 30 % | 0,55 | 6 runder |

Fart i rush er standardverdier. Hver by kan ha egne.

## Svar på seks spørsmål

Kontrollert mot `BOT_PROTOCOL.md` og motorkoden (`grocerybot-v2.11`) 21. desember 2026.

1. **Kan en bil bære annet enn varer til claimede ordrer?** Nei. `load` flytter bare varer som en claimet ordre i bilens kø mangler, i køens rekkefølge. Overskudd blir hos roboten. Forhåndsplukk må derfor vente i robotenes hender til en ordre er claimet.
2. **Kan en bil på vei få nye stopp?** Nei. Stoppene og rekkefølgen ligger fast ved `dispatch`. `route` endrer bare veien til neste stopp. `claim` er lov mens bilen er parkert eller på vei hjem (`return`), men de ordrene hører til neste tur. `return` midt i en tur sender lasten tilbake i køen.
3. **Når starter fristen?** `deadline_tick` er `null` til første claim, men verdien regnes fra **utgivelsen**: `utgitt + 8 + 30 + 3 × varer + ceil(meter / (allowance_kmh / 3,6) / 20)`. Når du claimer, endrer ikke fristen seg. Tidlig claim gir altså ikke senere frist, men sen claim stjeler tid. `unassign` nullstiller den ikke. Avstanden regnes fra den som claimet først sin butikk. `allowance_kmh` er 15,2 i Oslo og 16 i Kongsberg, og står i `rules`.
4. **`road_type` og fart:** Ja til begge. Hver kant er `[fra, til, meter, fartsgrense_kmh, road_type]`. Typene er `trunk`, `primary`, `secondary`, `tertiary`, `unclassified`, `residential`, `living_street`, `service`, samt `trunk_link`, `primary_link`, `secondary_link`, `tertiary_link` og `road` (Oslo, 9 kanter). Fartsgrensene går fra 5 til 80 km/t og varierer mellom byene. Bilfarten er `min(grense, 80) / (kalibrering × 1,15)`. Lyskryss, gangfelt og stoppskilt (`signals`, `crossings`, `stops`) gir ventetid.
5. **Tick til klokkeslett:** `klokke = 06:00 + 17 t × tick / 600`, altså 102 klokkesekunder per tick. Rush 07–09 er tick 36–105, og rush 15–17 er tick 318–388 (slutten er ekskludert). Bonusen avgjøres av klokken i det bilen kommer fram, ikke av når den kjørte.
6. **Er ordrenes varer kjent før claim?** Ja. Åpne ordrer viser `items_required`, `reward`, `drive_metres`, `drive_seconds`, adresse og node. Motstanderes claims, last og ruter er skjult.
