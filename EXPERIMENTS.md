# Forsøk

Snitt i poeng mot en annen versjon på samme seeds, paret per by og seed. ±2 SE er to standardfeil av differansen.
**Champion** er en godkjent versjon (v3, v4 …). **Eksperiment** heter `<champion>+<kode>-<navn>`. Avviste og pausede forsøk får ikke versjonsnummer.

| navn | basert på | endring | målt (byer, seeds, kamper) | resultat (diff ±2 SE) | status | git-tag |
|---|---|---|---|---|---|---|
| v3 | v2 | Raske ruter, stopp i butikken regnes som 10 runder, alle fem biler brukes | 8 byer, seeds 1–6, 48 kamper, 2 rivaler | snitt 23 981 poeng, 182,6 leveringer. Mot seg selv (to kjøringer): +69 ±145 (støygulv) | forrige champion (`GB_JIT=0` gir v3) | v3 |
| v4 | v3 | F: plukkingen for en bil starter først når bilen er 14 runder fra å parkere (just-in-time), så robotene ikke står ved lasteplassen med varer og venter | 8 byer, seeds 1–6 (48 kamper) og holdout 7–12 (48), 2 rivaler. Uten rivaler: seeds 1–3, 24 | seeds 1–6 +102 ±220, holdout +238 ±296, samlet 96 par **+170 ±184** (bootstrap 95 % [−15, +349], bedre på 59 av 96, fortegnstest p = 0,016). Uten rivaler −30 ±241 | **champion** | v4 |
| v4-c3 (referanse) | v4 | Ingen endring. Selvspill: rivalene er kopier av v4, 4 spillere per kamp | 8 byer, seeds 1–4, 32 kamper | snitt 19 845 poeng, 154,7 leveringer (ranked: 18 733 og 155) | referanse for forsøkene under | – |
| v4+A-claimtidlig | v4 | Bilen claimer når den er 40 (mot 20) runder fra butikken | 8 byer, seeds 1–4, 32 kamper, selvspill | −76 ±521 | avvist | – |
| v4+B-kjoretid | v4 | DRIVE_SLACK 1,0 (mot 1,2): mindre forsiktige kjøretider, flere ordrer per tur | som over | +291 ±407 (Trondheim −622 ±442, 0 av 4) | pause (lovende, ikke bekreftet) | – |
| v4+B-kjoretid-s11 | v4 | DRIVE_SLACK 1,1 | som over | +136 ±447 | pause | – |
| v4+B-stoppkost-6 | v4 | TRIP_COST 6 (mot 10) | som over | −19 ±388 | avvist | – |
| v4+B-stoppkost-14 | v4 | TRIP_COST 14 | som over | +98 ±438 | avvist (ikke tydelig) | – |
| v4+B-fyll-085 | v4 | Batchen fylles selv om raten faller til 85 % | som over | −565 ±538 | avvist | – |
| v4+A-rivalmodell-m6 | v4 | Hopper over ordrer der en rival er mer enn 6 runder nærmere kunden (GB_RIVAL, margin 6) | 8 byer, seeds 1–2 (16 kamper, stoppet tidlig), selvspill | −930 ±838. Tapte claims 4,6 mot 23,4 per kamp | avvist | – |
| v4+B-m11-t2 | v4 | Kjøretid 1,1 (M), Trondheim + Bergen | trinn 2: 2 byer, seeds 1–8, 600 runder, selvspill (stoppet etter 8 av 16) | −1 014 ±822 (Bergen −1 489 ±1 287, Trondheim −538 ±945) | avvist | – |
| v4+B-m13-t2 | v4 | Kjøretid 1,3 | som over | −629 ±558 (Bergen −818 ±611, Trondheim −440 ±992) | avvist | – |
| v4+D-c10-t2 | v4 | Sentralitetsstraff 1,0 | som over | −1 302 ±441 (Bergen −1 119 ±744, Trondheim −1 485 ±514) | avvist | – |
| v4+B-stoppkost-14-t2 | v4 | Stoppkost 14 | som over | −879 ±613 (Bergen −1 023 ±966, Trondheim −736 ±875) | avvist | – |
| v4-det (ny referanse) | v4 | Deterministisk tidsgrense (arbeidsgrense i stedet for klokke) i benchmark. Ranked uendret | 8 byer, seeds 1–4, 32 kamper, selvspill | +70 ±454 mot v4-c3 (samme nivå). Samme kjøring to ganger gir nøyaktig +0 | referanse | – |
| v4+A-hamstre1-t1 | v4 | Bilen claimer 1 ekstra ordre og holder den ulastet til neste tur | trinn 1: 2 byer, seeds 1–3, 300 runder, selvspill | −1 104 ±256 (bedre på 0 av 6) | avvist | – |
| v4+A-hamstre2-t1 | v4 | 2 ekstra ordrer | som over | −1 698 ±295 | avvist | – |
| v4+A-hamstre3-t1 | v4 | 3 ekstra ordrer | som over | −1 757 ±549 | avvist | – |
| v3+D-sentralitet | v3 | Rutene unngår knutepunkter (betweenness, 24 kilder, styrke 0,3, ×1,5 i rush, ikke nær stoppet) | 8 byer, seeds 1–6, 48 kamper, 2 rivaler | −130 ±199. Rush-kjøretid 14,77 mot 14,42 runder per levering | avvist | – |
| v3+E-dispatch | v3 | En parkert bil med full last tar med én ekstra ordre og venter på den | Oslo + Bergen, seeds 1–4, 8 kamper per variant, 2 rivaler | +105 ±473 (vent 10), −224 ±675 (vent 6) | pause | – |
| v3+C-forhandsplukk | v3 | Ledige roboter holder én vare av hver type klar (EWMA-rangert) | Oslo, 200 runder, seeds 1–3, 3 kamper per variant, 2 rivaler | snitt 5 073–5 197 mot 5 616 uten (−419 til −543) | pause | – |
| v3+A-rivalmodell | v3 | Hopper over åpne ordrer der en rival som kan claime nå er nærmere kunden enn oss (kjøretid fra butikk, margin 1 runde) | 8 byer, seeds 1–3, 24 kamper (stoppet tidlig), 2 rivaler | −4 311 ±1 507. Tapte claims 0,38 mot 4,69 per kamp | avvist | – |
| v4+P1-parallell | v4 | Varene i en tur grupperes etter nærhet og matches til roboter med Hungarian-algoritmen (GB_P1) | Trinn 1: 2 byer, seeds 1–3, 300 runder (6 par). Trinn 2: seeds 1–8, full lengde (16 par), selvspill | Trinn 1 −196 ±528. Trinn 2 **+8 ±460** (bedre på 10/16). Bil i butikken 18,5 % mot 18,5 % | avvist (ingen effekt) | – |
| v4+P2-staging | v4 | Ferdige roboter venter 2–4 steg fra lasteplassen og går inn når bilen parkerer (GB_STAGE). Med JIT 22 (GB_JIT=22) | Trinn 1 (6 par), trinn 2 for JIT 22 (16 par) | Trinn 1: −314 ±315 (JIT 14), −218 ±537 (JIT 22). Trinn 2 JIT 22: **−351 ±523** (bedre på 8/16). Bil i butikken 20,6 % mot 18,5 % | avvist | – |
| v4+P3-prioritet | v4 | Roboter for bilen som står og venter, eller parkerer først, går først i køen (GB_P3) | Trinn 1 (6 par), trinn 2 (16 par) | Trinn 1: −110 ±512. Trinn 2: **+179 ±435** (bedre på 9/16). Bil i butikken 18,2 % mot 18,5 % | pause (ikke tydelig positiv) | – |
| v4+P4-kort-dispatch | v4 | Bilen drar med de ferdige ordrene når resten ikke har noe lastet (de trekkes tilbake, 5 poeng hver) (GB_P4) | Trinn 1 (6 par) | ±0: utløste aldri | avvist (kan ikke utløses) | – |
| v4+V5a-fyll | v4 | Mens bilen venter på plukking (parkert ≤ 3 runder, eller på vei hjem) claimer den en nær ordre til hvis poeng per biltick øker og de andre ordrene mister høyst 5 poeng (GB_V5) | Trinn 1 (6 par), trinn 2 (16 par), trinn 3: 8 byer, seeds 1–4 (32 par), selvspill | Trinn 3 **+750 ±387** (bedre på 22/32). Ordrer per tur +1,08, leverte +8,5, biler står stille +1,6 pp | avvist: −992 ±888 mot reference (stoppet tidlig) | – |
| v4+V5b-terskel | v4 | Claim ikke et parti under T = 6,6 poeng per biltick, vent opptil 6 runder (GB_V5_T) | som over | Trinn 3 **+902 ±470** (bedre på 25/32). Ordrer per tur +0,37, leverte +7,1 | pause: ikke standard (se v4+V5b-rivalmatrise) | – |
| v4+V5ab-fyll-terskel | v4 | V5a og V5b sammen | som over, pluss holdout seeds 7–10 (32 par), `reference` med 2 rivaler (seeds 1–4) og uten rivaler (seeds 1–4) | Selvspill seeds 1–4 **+1 070 ±383** (26/32). Holdout **+608 ±416** (21/32). `reference` **−468 ±444** (4/16, stoppet tidlig). Uten rivaler −291 ±382 (16/32) | pause (V5a skader mot reference) | – |
| v4+V5b-rivalmatrise | v4 | V5b (GB_V5_T=6,6) mot v4 i ulike rivaloppsett: A) 1, 3, 7 kopier av v4, B) 3 reference + 4 kopier, C) 1, 2, 4 reference | Trinn 1 (usikkert): Trondheim og Bergen, seeds 1–4, 300 runder, 8 par (C4: 4 par). Holdout seeds 7–10 (32 par, selvspill) og uten rivaler seeds 1–4 (32 par) | A1 +36 ±458, A3 +106 ±244, A7 **+521 ±263**, B **+320 ±390**, C1 −658 ±883, C2 −25 ±309, C4 **−982 ±460 (stoppet tidlig)**. Holdout +202 ±412, uten rivaler −245 ±340 | ikke standard: negativ mot mange reference-rivaler | – |
| v4+V5b-A7-B-t2 | v4 | V5b (T = 6,6) i lobbyer på 8: A7 (7 kopier) og B (3 reference + 4 kopier) | Trinn 2: Oslo, Tromsø, Trondheim, seeds 1–8, 600 runder, 24 par per oppsett | A7 **+1 949 ±477** (22/24), +16,1 leverte. B **+977 ±508** (18/24), +7,5 leverte | **ai.py-standard fra 2026-12-22 (ranked-test)** | – |
| v4+V5c-adaptiv-T | v4 | T = 6,6 × kontestert × (1 − overskudd), målt over de siste 60 rundene: åpne ordrer per spiller, andel tapte claims og andel ordrer som utløper ubrukt (GB_V5C=1) | Trinn 1: Trondheim og Bergen, seeds 1–4, 300 runder, 8 par. Trinn 2 (A7 og C2): Oslo, Tromsø, Trondheim, seeds 1–8, 600 runder, 24 par. B trinn 2 er ikke kjørt | Trinn 1: A7 +412 ±256, B +130 ±701, C2 +129 ±270. Trinn 2: A7 **+1 842 ±475** (23/24), C2 **−1 ±619** (nøytral) | kandidat (B trinn 2 og holdout gjenstår) | – |
| V5b-mot-v4-R2-R3 | v4 | V5b (`bots/frozen_v5b.py`) mot v4 (`bots/frozen_v4.py`) med frosne rivaler. R2 = 7 × V5b, R3 = 3 reference + 4 × V5b | 8 spillere, 600 runder, 6 byer (Kongsberg, Bergen, Oslo, Tromsø, Trondheim, Bodø), seeds 1–4, 24 par per oppsett | R2 **+1 833 ±384** (24/24), plass −2,5 ±0,7 (4,1 mot 6,6), avstand til beste rival +1 918 ±556. R3 **+1 388 ±497** (22/24), plass −1,0 ±0,4 (2,7 mot 3,7), avstand +1 504 ±707. Bedre i alle 6 byer i begge | V5b holder mot V5b-rivaler | – |
| V5b+G-veinett | V5b | Aldri luftlinje-gjetning: kjøretiden i veinettet regnes alltid ut (`bots/exp_v5b_noguess.py`, GB_NOGUESS=1) | R3, 6 byer, seeds 1–4, 24 par | −8 ±338 (9/24), plass +0,1 ±0,3 | avvist (ingen effekt; luftlinje brukes i < 0,6 % av oppslagene) | – |
| V5c-mot-V5b | V5b | V5c (adaptiv T, GB_V5C=1 på `bots/frozen_v5b.py`) mot V5b | R3: 6 byer, seeds 1–4, 24 par. 4 reference-rivaler: 8 byer, seeds 1–4, 600 runder, 32 par | R3 −16 ±240 (13/24), plass +0,2 ±0,3. Mot 4 reference −117 ±292 (17/32) | avvist (ikke bedre enn V5b) | – |
| v4-mot-V5b-R4 | v4 | v4 (`bots/frozen_v4.py`) og V5b (`bots/frozen_v5b.py`) mot 8 raske rivaler (R4, 9 spillere) | R4: 6 byer, seeds 1–8, 600 runder, 48 par | V5b mot v4: **−1 009 ±773** (17/48), plass −0,2 ±0,4 (8,4 mot 8,6). V5b: 3,0 ordrer per tur mot 2,3, 51 tapte claims mot 181, men 592 tomme bilticks mot 60 | V5b er dårligere enn v4 mot raske rivaler | – |
| V5b+F-dockfix | V5b | GB_DOCKFIX=1: en tom dokket bil hoppes aldri over av tidsbudsjettet eller terskelen, og ventetelleren nullstilles ikke i tick uten ordrer | R4, 6 byer, seeds 1–8, 48 par | Mot V5b **+1 997 ±644** (42/48), plass −0,4 ±0,4, leverte +16,6 ±5,5, tomme bilticks 592 → 107. Mot v4 **+988 ±400** (33/48), plass −0,6 ±0,4 (8,1 mot 8,6) | kandidat (ikke bekreftet på nye seeds, ikke standard) | – |
| v4+F-dockfix | v4 | v4 (GB_V5_T=0) med GB_DOCKFIX=1 | R4, 6 byer, seeds 1–8, 48 par | Mot v4: +94 ±402 (24/48), tomme bilticks 60 → 42. Mot V5b+F: **−894 ±354**, og V5b+F vinner 38/48. Derfor er V5b+F grunnlaget for S1–S4 | avvist (V5b+F er bedre) | – |
| V5b+F+S1-straks | V5b+F | GB_CLAIM_AHEAD=1000: biler på vei hjem claimer uansett avstand | R4, 6 byer, seeds 1–8, 48 par | Mot V5b+F: −27 ±241 (21/48), plass −0,3 ±0,5, ordrer per tur og tomme bilticks uendret | avvist (ingen effekt). S2–S4 ble ikke kjørt: småjusteringene ble stoppet for v6 | – |
| v6 (8 kamper) | v4 | bots/v6.py: ny claim-strategi (samlet grådig fordeling over alle biler hvert tick, pris per bil-tick LAMBDA=6, tom dokket bil tar alltid beste ordre, dra når full eller når ingen ordre lønner seg). Ruting, plukking og lasting er v4 | R4, kongsberg/bergen/oslo/trondheim, seeds 1–2, 8 par | Mot v4: **+3 140 ±1 354** (7/8), plass 6,2 mot 8,8, 4,2 ordrer per tur (mål ≥ 4: nådd), 0,8 km per levering (mål < 1,3: nådd), 200 tomme bilticks mot 68 (mål: nesten ingen, ikke nådd) | kandidat. Fulle seeds 1–8 (48 par): mot v4 **+2 877 ±467** (47/48), plass 6,0 mot 8,6, 4,2 ordrer per tur, 0,7 km, 184 tomme bilticks mot 60, 119 tapte claims mot 181. Mot V5b+F **+1 888 ±511** (40/48) | – |
| v6+R-hjemvei | v6 | GB_V6_AHEAD=20 (standard i bots/v6.py): en tom bil under 20 tick fra butikken tar også alltid den beste ordren, så robotene plukker før den er inne. GB_V6_AHEAD=0 gir v6 første versjon | R4, 6 byer, seeds 1–8, 48 par | Mot v6: **+1 729 ±331** (46/48), plass 2,4 mot 6,0, avstand til beste rival −516, leverte +15, tomme bilticks 184 → 85, tapte claims +30 | **bekreftet**. Seeds 21–28 (48 par, ikke tunet der), mot v4: **+4 429 ±507** (47/48), plass 2,9 mot 8,8, 173 leverte mot 132, 4,2 ordrer per tur mot 2,3, 0,7 km, tomme bilticks 77 mot 61 (+17 ±24, ikke signifikant) | – |

**Støygulv:** Botens tidsbudsjett (0,35 s per runde) er klokkebasert, så to kjøringer av samme versjon er ikke identiske
(29 av 48 kamper ble like). Forskjeller under ca. ±150 poeng samlet kan ikke skilles fra støy.

## Detaljer

### v6: ny claim-strategi (2026-12-22/23)

Alle tall er fra R4: 9 spillere, oss og 8 raske, kalibrerte rivaler (`bots/fast_rival.py`), i byene Kongsberg, Bergen, Oslo, Tromsø, Trondheim og Bodø. Kampene er parede, og ± er 2 standardfeil.

**Steg 3, rest av forrige plan.**
- v4+F-dockfix ga +94 ±402 mot v4, og −894 ±354 mot V5b+F. V5b+F ble derfor grunnlaget.
- S1-straks ga −27 ±241 mot V5b+F og ble avvist.
- S2–S4 ble ikke kjørt, fordi vi stoppet småjusteringene for å bygge v6.

**v6 (`bots/v6.py`).**
- Ruting, plukking og lasting er v4 uendret, lastet fra `bots/frozen_v4.py`. Bare claim-logikken og avreisen er nye.
- Hver bil har en plan. Planens verdi er forventede poeng minus LAMBDA (6 poeng per bil-tick) ganger tiden til bilen er hjemme igjen, pluss TRIP_COST.
- Hvert tick fordeles ordrene grådig over alle par av bil og ordre, samlet. Algoritmen velger den innsettingen som øker verdien mest: ekstra kjøretid i veinettet, forsinkelse og sen levering for de andre ordrene, og slutten av kampen.
- Kjøretider kommer fra søketrær. Mangler treet fra a, leses treet fra b baklengs, før luftlinje brukes.
- En tom bil tar alltid den beste ordren, enten den er dokket eller under 20 tick fra butikken.
- En lastet bil drar når den er full, eller når ingen ordre lønner seg lenger.

**Hvorfor v6 først hadde mange tomme bilticks.** Vi målte årsaken for hvert tomme biltick i Kongsberg 1 og 2, Oslo 1 og Trondheim 1.
- Alle turer endte med at bilen kom hjem tom. En bil på vei hjem claimet bare når det ga gevinst, og det skjedde nesten aldri.
- Bilen ventet derfor ett tick på svar på claimen. Deretter tapte den ofte kappløpet, i Kongsberg 120–140 ganger per kamp.
- I tillegg var brettet tomt: i Kongsberg var det ingen åpne ordrer i 330 av 600 tick.
- Rettingen var at en tom bil på vei hjem, under 20 tick fra butikken, også tar den beste ordren. Det er `GB_V6_AHEAD=20`, og `GB_V6_AHEAD=0` gir første versjon.

**Resultater.**

| | seeds 1–8 | seeds 21–28 (ikke tunet) |
|---|---|---|
| v6 mot v4 | +2 877 ±467 (47/48) | – |
| v6+R mot v6 | +1 729 ±331 (46/48), plass 2,4 mot 6,0, tomme bilticks 184 → 85 | – |
| v6+R mot v4 | – | **+4 429 ±507** (47/48), plass 2,9 mot 8,8 |

**Målene fra ranked-loggen.**

| mål | kamploggen | v6+R, seeds 21–28 | status |
|---|---|---|---|
| ordrer per tur ≥ 4 | 3,2 | 4,2 | nådd |
| km per levering < 1,3 | 1,8 | 0,7 | nådd, men v4 har 0,8 i simulatoren, så målet sier lite her |
| nesten ingen tomme bilticks | 138 | 77 | ikke nådd. v4 har 61; resten er mest tomt brett i Kongsberg |

**Klar for ranked.**
- Sanntid er testet med python3.12, samme Python som ranked.sh bruker. Det var 600 tick, klokkebasert tidsgrense og 8 raske rivaler, i Oslo, Bergen og Trondheim med seed 1. Svartiden er json.loads av staten pluss bot.actions:

  | by | p50 | p99 | maks | mistede tick (> 750 ms) | plass |
  |---|---|---|---|---|---|
  | Oslo | 6,4 ms | 74 ms | 186 ms | 0 | 3 |
  | Bergen | 6,5 ms | 78 ms | 134 ms | 0 | 3 |
  | Trondheim | 6,6 ms | 78 ms | 175 ms | 0 | 5 |

  Kravet var p99 under 600 ms og 0 mistede tick, og det er oppfylt.
- `tests/test_v6_robust.py` dekker tre tilfeller:
  - en feil midt i kampen: den ticken sendes bare wait, og deretter spiller boten videre;
  - en ny bot midt i kampen;
  - en ny tilkobling gjennom play_logged.py, med match_start på nytt og en linje som ikke er JSON. Testen sjekker også at versjonen står i loggen.
- `play_logged.py` kjører v6 som standard. `GB_BOT=v4` gir v4 (`bots/frozen_v4.py`) som reserve.
- Kamploggen får `"bot": "v6"` i match_start.
- ai.py var uendret (V5b) fram til 2026-12-23. Da ble ai.py v6, som én fil med v4 sin ruting og plukking og v6 sin claim-logikk. Den er sjekket mot bots/v6.py: samme handlinger i hver tick i Oslo 1, Kongsberg 2, Bergen 3 og Trondheim 21. V5b ligger i bots/frozen_v5b.py.

**Hvorfor v6 prøver så få nye ordrer i samme tick.** Analysen er fra Oslo, seeds 1–8, med v6 slik den er tagget.
- Det kommer 1 567 nye ordrer per kamp, og v6 prøver 10 % av dem i samme tick. Snittet over de 6 byene er ca. 20 %.
- Vi leverer 172 av 1 567 ordrer (11 %). Med 9 spillere tilsvarer det omtrent vår del av kapasiteten.
- «Nær» betyr under 13 tick fra butikken vår, som er snittet for ordrene vi prøver.

| grunn (andel av nye ordrer) | langt | nær | ble våre senere (langt / nær) |
|---|---|---|---|
| ingen ledig plass: ingen bil kan claime | 32,6 % | 6,9 % | 1 % / 16 % |
| ingen ledig plass: plassen gikk til bedre ordrer | 1,3 % | 0,6 % | 8 % / 7 % |
| for langt unna: kjøringen koster mer enn ordren gir | 33,3 % | 1,6 % | 3 % / 11 % |
| for langt unna: rekkes ikke | 4,9 % | 0,6 % | 0 % / 0 % |
| dårlig verdi (tom bil, lastet bil venter, bil på vei hjem) | 1,8 % | 1,6 % | 5 % / 20 % |
| annen grunn (utenfor de 30 beste) | 4,4 % | 0 % | 0 % |
| prøvd i samme tick | 4,8 % | 5,4 % | 61 % / 83 % |

Funn:
- **Langt unna (70 %):** de fleste ordrene vi ikke prøver, ligger langt unna og blir nesten aldri våre. Det er riktig å la dem gå.
- **Nær, men ingen ledig bil (871 ordrer, ca. 109 per kamp):** dette er den eneste store gruppen som lønner seg å se på. Når vi prøver på en nær ordre, vinner vi 83 %. Når ingen bil kan claime, blir bare 16 % av dem våre senere.

Forslaget, som ikke er bygget, er en reservebil: en lastet bil venter noen tick på nære ordrer når ingen andre biler kan claime snart.

### Feilen i starten, og raske rivaler i simulatoren (2026-12-22 kveld)

**Steg 1: hvorfor sto bilene tomme i starten av ranked-kampen?** Loggen er spilt av inn i boten (`replay.py` i scratch, tilstandene fra loggen, samme bot).
- *Tick 0:* 90 åpne ordrer og fem ledige biler, men bare t1–t3 claimet. Terskelen var ikke årsaken. Claim-løkka stopper når tidsbudsjettet på 0,35 s er brukt («de andre bilene claimer neste tick»). Med Python 3.9, som klienten startet boten med, tok de tre første partiene 329 ms (220 + 43 + 66). I neste tick var ordrene borte. I simulatoren (deterministisk, 8 nye kartsøk per tick) claimet bare t1 på tick 0, så alle tidligere simulatorkamper hadde samme svake start, også for kopiene.
- *Tick 1–35:* ordrene kom hver 3. tick (7–8 stykker) og var borte ticket etter. Med T = 6,6 holdt terskelen t3–t5 igjen hver gang (partiverdi 3,5–6,3). Ventegrensen på 6 slapp dem ikke løs fordi telleren ble satt til 0 i hvert tick uten åpne ordrer (1 → 0 → 1 → 0). Den nådde 6 først i tick 35. Med GB_V5_T=0 claimer t3 og t4 hver gang det kommer ordrer.
- *Rettet bak flagg (av som standard):* `GB_DOCKFIX=1` i `ai.py`. En tom, dokket bil hoppes aldri over, verken av tidsbudsjettet (den bruker grove kjøretider når nye kartsøk ikke rekkes) eller av terskelen. Et tick uten ordrer nullstiller ikke lenger ventetelleren. Avspilt med Python 3.9 claimer alle fem på tick 0 (395 ms). Uten flagget spiller `ai.py` likt som `bots/frozen_v5b.py`. Testene står i `tests/test_claims.py`: alle fem claimer på tick 0, og en bil som tapte alt claimer neste gang det kommer ordrer. Begge feiler uten flagget.
- `ranked.sh` starter nå boten med nyeste Python som finnes (3.12 her) i stedet for Mac-ens 3.9.

**Steg 2: raske rivaler.** `bots/fast_rival.py` er en kopi av `ai.py` uten terskel. Alle biler claimer, også på vei hjem (CLAIM_AHEAD 1000). Dokket bil hoppes aldri over. Mens bilen laster eller kjører hjem fyller den på med nære ordrer (V5a, vindu 15 tick, tap 10). Søkebudsjettet er 40 kartsøk per tick. Kalibrert mot ranked-loggen (6 byer, seed 1, 9 spillere, V5b som oss):

| | uten påfylling | med påfylling (valgt) | ranked Oslo |
|---|---|---|---|
| ordrer borte innen 1 tick | 31 % | 64 % | 60 % |
| utløpte ordrer | 15 | 5 | 13 |
| rivalenes leveringer per tur | 3,17 | 4,23 | 4,2 |
| rivalene leverte | 130–178 | 128–194 (median 167) | 135–192 |
| V5b leverte, plass | 174, 2,2 | **124, 8,7** | **134, 8** |
| V5b ordrer per tur, tapte claims | 3,71, 22 | 3,14, 48 | 3,19, 41 |

**R4** = 9 spillere: oss + 8 × `bots/fast_rival.py`, i Kongsberg, Bergen, Oslo, Tromsø, Trondheim og Bodø. Resultater mot de trege rivalene (R1–R3, reference) teller ikke lenger for valg. Simulatoren måler også andelen nye ordrer vi claimer i samme tick som de kommer (`claims.fresh_same_tick`).

### Ranked 2026-12-22 kl. 19, Oslo, 9 spillere (første kamp med logg)

Plass 8 av 9, 16 857 poeng, 134 leverte (124 i tide), 0 tapte runder. Vinner Sand Sjøl 23 378 (192 leverte). Loggen: `logs/ranked/20261222-184534_oslo.jsonl.gz`.
- **Ordrer per tur er den store forskjellen:** vi hadde 3,19 mot 4,05–4,82 hos alle rivalene, med like mange turer (42 mot 28–47). Med 4,1 per tur hadde vi levert ca. 172, omtrent som plass 2–3.
- **Rivalene claimer straks:** median 1 runde fra ordren vises (68 % innen 1 runde), mot vår median på 4. Rivalene tok 63 ordrer innen 8 runder fra vår butikk (7 156 poeng), mot 37 for oss. Kopiene av oss selv i simulatoren claimer tregere (median 4–10), så R2 og R3 undervurderer kampen om ordrene.
- **Starten var svak:** 24 av 41 tapte claim-kappløp kom i runde 0–50 (rivalens bil median 6 runder unna, vår 15). Ved runde 200 hadde vi lavest score (4 756 mot 5 212–7 222).
- **Butikken vår ligger i utkanten** (median 25 runder til ordrene, nest verst), men vinneren lå enda lenger ut (26) og vant med korte turer (median 29 runder mot vår 41) og biler hjemme 42 % av tiden.
- Robotene var ikke flaskehalsen (66 % av handlingene var vent). Bilene sto 18 % av tiden i butikken og ventet på varer.
- Hamstring: MamaG fikk trukket ca. 9 ordrer à 50 ved slutten, Optimus Claudius 6 og Jonelix 5. Vinneren hadde 0.

### Frosne rivaler, ranked-logg og plan med seks steg (2026-12-22)

**Oppsett.** Rivalene er nå frosne filer, uavhengige av `ai.py`: `bots/frozen_v4.py` (spiller som v4) og `bots/frozen_v5b.py` (V5b, T = 6,6, ventetid 6), begge kopier av `ai.py` fra 88a9d0c. `benchmark.py --rival-bot` velger rivalen (standard `bots/frozen_v4.py`), og kjøringen lagrer `rival_bot` og `mix_reference`. Hovedtesten er 8 spillere, 600 runder, parede seeds, i byene med plass til 8 (Kongsberg, Bergen, Oslo, Tromsø, Trondheim, Bodø). R1 = 7 frosne v4, R2 = 7 frosne V5b, R3 = 3 reference + 4 frosne V5b. Rapporten gir poeng, plassering og avstand til beste rival med ±2 SE.

**Steg 1: ranked-logg.** `ranklog.py` skriver én fil per kamp, `logs/ranked/<tid>_<by>.jsonl.gz` (gitignored, som `results/ranked/`): kart (noder og kanter én gang), og per runde rush, score, alle biler (rivalenes posisjon og status, våre med kø og last), våre roboter, alle ordrer vi ser (faste felt første gang), endringer i `traffic.slow_edges` og `events`, våre handlinger, `rejected` og til slutt `game_over`. Felt med navn som token/key/secret/auth/seat fjernes, og miljøvariabler leses aldri. Boten gir loggen rå linjer først etter at svaret er sendt, og en egen tråd pakker ut og skriver gzip hver 25. runde. `ai.py` er ikke endret: `play_logged.py` kjører `ai.Bot` med logg, og `./ranked.sh` bruker den, tar opp klientens utskrift (rating) i `logs/ranked/<tid>.cli.txt` med tokenet fjernet, og kjører `analyze_ranked.py --last` etter kampen. Klienten gir ikke `match_results` (rating før og etter) til boten, så ratingen leses fra opptaket. Prøvd: practice via klienten (Oslo, 120 runder): 0 tapte runder, 0,58 MB. Simulatoren (`run_match(..., log=…)`): 1,46 MB for 600 runder med 8 spillere. `analyze_ranked.py --selftest` sjekker gjetningene mot fasit. 1 022 av 1 027 ordrer fikk riktig utfall (rival eller utløpt), og hvilken rival som tok ordren er riktig i 81 %. Regelen: bilen som drar hjemmefra etter claimet og får poeng ved adressen. Med bare nærhet var det 67 %. Dashboardet har fått fanen «Ranked» (`dashboard/ranked.html`). `tests/test_ranklog.py` fant at hver 25. runde mistet handlingene sine, og det er rettet.

**Ekstra: luftlinje, omveier og blindveier (V5b, seed 1, alle 8 byer, R3-lobby).** Luftlinje brukes bare som reserve (`Roads._guess`, 1,4 × avstand ved 25 km/t) når søkebudsjettet for nye kartsøk er brukt opp: 0,24–0,56 % av kjøretidsoppslagene. Gjetningen er for lav (median 0,45–0,80 av sann tid). Ordrepar etter hverandre i samme tur med veilengde over 3 × luftlinje: 1–12 per kamp, 0,4–3,1 % av biltiden over vanlig omvei (Kongsberg 3,1 %, Molde 2,2 %, Tromsø 2,1 %, Grimstad 2,0 %). Bare 6 av 54 slike par bygde på gjetning, så resten valgte boten med riktig kjøretid. Den delen som kan skyldes luftlinje er under 0,5 % av biltiden i alle byer. Blindvei-turer der en annen åpen ordre i samme blindvei ble liggende: 1 i alt (bilen var full, og vi tok ordren senere). Bilen kjører aldri inn til enden av en gate uten stopp (0 slike vendinger i 2 600 ruter). Ved stoppet snur den når veien tilbake er raskest. Ellers kjører den videre fordi det er raskere, eller fordi gata er enveis (ruten er raskeste vei med kantene slik de er, og `route` krever at kantene finnes og har riktig retning). Kart over de 5 verste parene: `results/analysis/omveier.html`. Flagget `GB_NOGUESS=1` (aldri luftlinje) ligger i `bots/exp_v5b_noguess.py` og måles som V5b+G-veinett i R3.

### V5b som standard i ai.py, og V5c (2026-12-22)

**Endring.** `ai.py` bruker nå V5b som standard (`GB_V5_T` har standardverdi 6,6) fordi eieren vil teste V5b i ranked. Dette er ikke en godkjent champion etter reglene (4 reference-rivaler ga −982 ±460 i trinn 1), så det er ikke tagget v5. `GB_V5_T=0` gir spill identisk med v4 (verifisert: 8 byer, 300 runder, 0 ulike handlinger). Benchmarks som skal sammenlignes mot v4 må nå sette `--env GB_V5_T=0`, og selvspill-rivalene (kopier av ai.py uten GB_-flagg) er nå også V5b. `bots/v5b.py` gjør det samme og kan fortsatt brukes.

**V5c.** Signalene er målt i v4-spill (Trondheim og Bergen, seed 1, 300 runder): andel ordrer som utløper ubrukt er 0,39–0,41 mot reference-rivaler og 0,02–0,18 mot kopier. Åpne ordrer per spiller er 7,3–7,6 mot reference og 2,6–5,6 mot kopier. Andel tapte claims er nesten 0 bortsett fra A7 (0,20). Grensene er satt ut fra disse signalene, ikke ut fra poeng, men de er valgt på de samme oppsettene som testes og må bekreftes på holdout-seeds. Trinn 2: V5c får samme gevinst som V5b i A7 (+1 842 mot +1 949) og er nøytral mot 2 reference-rivaler (−1 ±619), mens V5b alene var −25 ±309 i trinn 1 og klart negativ mot 4. B (blandet lobby) i trinn 2 og holdout seeds 7–10 er ikke kjørt (tidsfrist for ranked 14:45).

### V5b mot ulike rivaler (2026-12-22)

**Forutsetning rettet.** `reference`-botene er svake rivaler: de scorer 9 114 i snitt mot v4 sine 24 183 i en lobby på 3. Kopiene av v4 i selvspill scorer 20 039. 184 leverte og 24 183 poeng er altså vår score mot svake rivaler, ikke rivalenes. Selvspill er den modusen som ligner ranked (ca. 155 leverte og 19 800 poeng).

**Byrapport (v4, 16 seeds, 600 runder, selvspill, 3 rivaler).** Bergen 19 956 (sd 1 345) og Trondheim 19 829 (sd 752): forskjellen er 127 poeng mot en usikkerhet på ca. ±390, så «Bergen er vanskeligst» fra de tidligere kjøringene var støy. Bilene står 18,5 % og 19,7 % i butikken, 1 % tomme, robotene uten oppgave 49 %. Bergen har dobbelt så mange utløpte ordrer (45 mot 23) men samme score, så utløpte ordrer er et tak og ikke tapte poeng. Sene leveringer koster ca. 150 poeng. Én felles konfig er riktig.

**Resultat for V5b alene.** Selvspill seeds 1–4 +902 ±470 (25/32, trinn 3), holdout seeds 7–10 +202 ±412 (22/32), sammen 64 par ca. +550. Mekanismen er at tapte claim-kappløp halveres (21,8 → 11,4 per kamp på holdout) og ordrer per tur øker (3,38 → 3,60). Uten rivaler −245 ±340 (12/32).

**Rivalmatrise (trinn 1, usikkert: 8 par per oppsett, 300 runder).**
- Antall kopier av v4: effekten vokser med antall rivaler: 1 kopi +36, 3 kopier +106, 7 kopier +521 ±263 (7/8).
- Blandet lobby på 8 (3 reference + 4 kopier): +320 ±390 (7/8).
- Bare reference-rivaler: C1 −658 ±883, C2 −25 ±309, C4 −982 ±460 (stoppet tidlig, 0/4). Effekten blir mer negativ jo flere reference-rivaler. Andelen ordrer vi tar faller (21,3 → 19,8 %) og bilene står lenger stille, selv om tapte claim-kappløp også faller.

**Beslutning.** Regelen var at V5b bare blir standard hvis den er positiv eller nøytral i A, B og C. C4 er klart negativ (−2,1 SE etter 4 par, usikkert), så V5b blir ikke standard, og v4 beholdes. V5b hjelper mot sterke rivaler (kopier av v4, også i blandet lobby) og skader mot flere svake. Flaggene `GB_V5` og `GB_V5_T` står av. Ikke gjort: trinn 2 (3 byer, seeds 1–8, full lengde) for A7, B og C4, og å la T avhenge av hvor sterke rivalene er (for eksempel rivalenes score mot vår i `state.scores`).

### v5-regel: fyll opp mens bilen venter, og terskel (2026-12-22)

**Regel.** Verdi = forventede poeng (reward, rushbonus, forsinkelse) delt på biltid (tur-retur pluss lasting). V5a: mens bilen er parkert (første 3 rundene) eller på vei hjem og venter på plukking, claimer den en nær ordre til (opptil 5) hvis poeng per biltick øker og ordrene den allerede har mister høyst 5 poeng. Ventingen er gratis i dette vinduet, fordi ekstraordren plukkes parallelt (målt: bilen står ca. 12 runder uansett). V5b: T = 6,6 poeng per biltick (målt snitt). Et parti under T claimes ikke før bilen har ventet 6 runder. «Vent W ticks» som egen regel ble ikke bygd, fordi E (dispatch-timing) allerede viste at det sjelden lønner seg (1 av 37 turer).

**Resultat i selvspill (tre rivaler, kalibrert mot ranked: ca. 155 leverte, 19 800 poeng).** Trinn 3, 32 par: V5a +750 ±387, V5b +902 ±470, begge +1 070 ±383 (26/32, positiv i alle 8 byer). Holdout seeds 7–10: +608 ±416. Poeng per biltick +0,36 og +10 leverte ordrer per kamp.

**Resultat mot andre motstandere.** Mot `reference` med 2 rivaler: −468 ±444, stoppet tidlig (bedre på 4/16, Bodø −1 838, Grimstad −1 019, Oslo −970). Uten rivaler: −291 ±382. Ordrer per tur øker likevel med 0,6–0,9, men flere leveringer blir det ikke, og bilene står 2–4 prosentpoeng lenger stille. Gevinsten ser altså ut til å komme av konkurransen om ordrene (tidligere claims mot sterke rivaler), ikke av at bilene blir mer effektive i seg selv.

**Status.** Flaggene `GB_V5=1` og `GB_V5_T=6.6` er av som standard, så `ai.py` spiller fortsatt som v4. Ikke gjort: vindu og T er ikke tunet, V5a og V5b er ikke testet hver for seg mot `reference`, og T er fast (ikke justert etter løpende poeng per biltick).

### Plukking: P1–P4 (2026-12-22)

**Måling (16 kamper, 8 byer, selvspill, 752 turer).** Per tur: claim til bilen parkerer 10,6 runder, parkert til siste vare plukket 1,9, siste vare plukket til avgang 10,6, bilen venter totalt 12,5 runder, hvorav 1,0 er ferdig lastet til avgang. 18,0 varer og 3,3 ordrer per tur. Brukte roboter per tur 6,3 (minimum for 3 varer per robot er 6,3), 4,8 jobber samtidig, 0 % av turene har én robot. 9,5 av 20 roboter står uten jobb mens en bil venter. 6,8 steg per vare (3,4 runder). Forutsetningen «trolig én robot per ordre» stemte ikke: varene er allerede fordelt.

**Regler.** `claim` er bare lov mens bilen står parkert eller er på vei hjem (`returning`), ikke mens den leverer. Delvise `dispatch` er lov, men resten av køen blir stående claimet til bilen er tilbake, og `unassign` (5 poeng) er bare lov før noe er lastet.

**Resultat.** Se tabellen. Ingen endring slo v4. P4 utløste aldri, fordi restordrene alltid har varer lastet. Av de 3 900 poengene ble ingenting hentet som kan skilles fra støy (beste: P3 +179 ±435). Ventetiden består i hovedsak av gange til bayen, kø på tre lasteplasser (to bølger med 6 roboter) og 3 runder i motoren.

Koden ligger i `ai.py` bak flaggene `GB_P1`, `GB_STAGE` (med `GB_STAGE_MIN`/`GB_STAGE_MAX`), `GB_P3` og `GB_P4`, alle av som standard. Standard er bevist lik v4 (8 byer, 300 runder, 0 ulike handlinger).

### Slankere ai.py og hva som holder igjen plukkingen (2026-12-21)

**Slanking.** `ai.py` er kuttet fra 804 til 565 linjer. Fjernet er koden for C (forhåndsplukk), D (sentralitet), E (dispatch-timing), A (rivalfilter), hamstring og konfig per by. De ligger uendret i `bots/v4_med_forsok.py`, så flaggene `GB_PREPICK`, `GB_CENTRAL`, `GB_TOPUP`, `GB_RIVAL` og `GB_HOARD` i beskrivelsene under gjelder den filen. Beholdt i `ai.py`: JIT 14, deterministisk modus og miljøvariablene `GB_DRIVE_SLACK`, `GB_CLAIM_AHEAD`, `GB_TRIP_COST`, `GB_FILL`, `GB_JIT`. Bevis for identisk oppførsel: begge filene fikk samme tilstand i 16 hele kamper (8 byer, seeds 1–2, tre rivaler, 9 600 runder), og handlingene var like i hver runde (0 ulike). Enhetstestene går.

**Biler (trinn 2, 16 kamper, selvspill, 699 turer).** Valgt stopprekkefølge er 1,7 % fra optimal, og faktisk kjøretid er 1,18 × fri-flyt. Batching sparer 52 % veitid mot enkeltleveringer. Rute og stopprekkefølge er ikke flaskehalsen.

**Plukking (samme 16 kamper).** En bil står i snitt 13 runder i butikken per tur (19,6 % av biltiden). Fordeling av disse rundene: 38,6 % roboter med varer går til bilen eller venter på lasteplass, 31,9 % roboter går fortsatt til hyllene, 16,0 % alt lastet og motoren bruker 2 runder på selve lastingen (kan ikke fjernes), 8,0 % siste varer lastes, 5,5 % varer uten ledig robot. Ved ankomst er ingen tur ferdig plukket. I snitt er 4,2 av 18 varer ikke plukket, 8,8 ligger i robothender og resten lastes eller mangler robot. Ledige roboter finnes (ca. 10 uten jobb), så problemet er ikke for få roboter, men at plukkingen starter for sent og at ferdige roboter må gå til lasteplassen og vente der. Ikke testet: å la ferdige roboter vente utenfor lasteplassen og starte plukkingen tidligere (neste forsøk, F).


### Måleoppsett
8 byer × seeds 1–6, 600 runder, `medium`, 2 referanseboter fra motoren (`--opponents 2`). En full måling tar ca. 10–13 minutter på 7 kjerner.
Kjør aldri to målinger samtidig: klokkebasert tidsbudsjett gjør at last endrer resultatet. Resultater i `results/runs/` heter `<tid>_<versjonsnavn>.json`.
Jeg fant ingen v2-boter på GitHub å kjøre mot (de som finnes er for v1), og ingen kode fra andres repoer er brukt.

### v3: hvor biltiden går
Per tur (Oslo, 400 runder, 26 turer): 3,9 ordrer og 20,9 varer. Bilen står parkert 11,4 runder før dispatch. Fra første lasting til siste ordre er klar går
det 8,3 runder, fordi robotene kommer i rekker etter lange turer fra parkeringen til lasteplassene. Gangavstanden i butikken er flaskehalsen.
Tre største flaskehalser (poeng per kamp): lastebiler som venter på plukking og lasting (22,7 % av biltiden, ca. 5 450), utløpte ordrer (ca. 20 000, men overdrevet med motstandere:
tallet teller alle spilleres ordrer), sene leveringer (47,6 av 183, ca. 250).

### v4: just-in-time plukking (F)
**Diagnose** (Oslo, 300 runder): en plukketur tar 5,3 runder, turen til lasteplassen 5,5 runder, og så står roboten i snitt 8,3 runder ved lasteplassen og venter på at bilen skal parkere,
mens den holder varer og ikke kan ta nye oppdrag. Når flere biler laster samtidig blir noen biler ferdige sent fordi robotene er bundet opp.
**Endring:** `_assign_orders` hopper over biler som er mer enn `GB_JIT` (14) runder fra å parkere. Plukkingen starter da senere, men fortsatt tidsnok til at robotene er framme når bilen parkerer.
Screening (Oslo, Bergen, Trondheim, Molde, seeds 1–2): lead 10 +281 ±549, lead 14 +546 ±599.
**Per by, samlet 96 par (diff mot v3, ±2 SE):** Bergen +635 ±573, Bodø +111 ±353, Grimstad −73 ±398, Kongsberg +280 ±643, Molde −15 ±732, Oslo +210 ±634, Tromsø +239 ±292, Trondheim −24 ±395. Ingen by klart dårligere.
Andre tall: blokkerte roboter 3,8 % → 2,9 %, steg rett tilbake 677 → 485 per kamp, leveringer 183,1 → 184,6, lastetid 22,5 % → 22,1 %, rush-kjøretid uendret (14,34 mot 14,29).
**Forbehold:** Effekten er liten (ca. +0,7 %), og konfidensintervallet rører så vidt null. Uten motstandere er den nøytral (−30 ±241), så gevinsten kommer av at flere ordrer gir travlere biler.
Ingen by er så god at den bør ha endringen alene (størst er Bergen +635 ±573, ikke klart). Lead 14 er den eneste som er målt fullt ut; lead 10 og høyere/lavere er ikke testet på alle byer.
**Ikke gjort av F:** nearest neighbour + 2-opt og WHCA* (kollisjonsfri planlegging) er ikke bygd. Blokkering er bare 2,9 % av robottiden, så taket er lavt.

### Ranked-kamp (nr. 4 av 8) og kalibrert oppsett
Resultat: 155 leverte (150 i tide), 18 733 poeng. Vinneren 196 leverte og 22 772 poeng. Poeng per levering er like (121 mot 116), så gapet er volum.
**Det gamle oppsettet var for snilt.** Mot 7 av motorens referanseboter fikk v4 25–28 000 poeng og 209–235 leveringer, og 430–490 ordrer utløp ubrukt. I ranked tok rivalene nesten alle ordrene.
Nytt oppsett (`--rivals self --crowd 3`): rivalene er kopier av v4 (champion med standardflagg), 4 spillere per kamp. Da blir tilbudet knapt (41 av 696 ordrer utløper i Oslo) og tallene ligner ranked (155 leverte, ca. 19 800 poeng).
Full lobby (opptil 8 spillere) er for dyr: en måling gikk i over en time.

**Analyse av v4 i selvspill** (32 kamper): 128 poeng per levering, 6,6 poeng per bil-runde. Bilene er 78,8 % på veien, 20,1 % hjemme og laster, 0,9 % tomme med åpne ordrer.
3,3 ordrer per tur (4,0 uten rivaler), 1,17 km per ordre, 15,6 kjøringsrunder per levering. Tid fra ordre vises til claim: 7,4 runder. Tapte claims 23,4 per kamp. Ordrer som utløper: 28,9 av 696.
I tide 86 %, bare 123 poeng tapt til forsinkelser. Første levering ved runde 35 (ca. 700 s). Roboter uten oppgave 51 %.
**Tolkning:** Volumet styres av hvor mange ordrer bilen får med per tur, og av kjøretiden per levering. Når rivalene tar ordrene først, finnes det færre nære ordrer å klynge. Starten er ikke treg: din ranked-kamp hadde første levering ved runde 28, raskere enn simuleringens 35.
Forsinkelser koster nesten ingenting (8 runder for sent = −5 prosentpoeng), så mer forsiktighet gir ikke noe.

**Parameterforsøkene** (claim 40, kjøretid 1,0 og 1,1, stoppkost 6 og 14, fyll 85 %) ligger alle innenfor støyen (±400–540 på 32 kamper), bortsett fra fyll 85 % som var dårligere. DRIVE_SLACK 1,0 er det mest lovende (+291 ±407, sju av åtte byer positive), men Trondheim er klart dårligere og ordrer claimet-men-ikke-levert steg fra 0,28 til 1,00 per kamp.
«Order thief = 0» kan ikke undersøkes her: simulatoren rapporterer ikke den målingen. Tapte claims er 23 per kamp, så vi vinner og taper claims også her.

**Rivalmodell i selvspill (A, margin 6):** tapte claims falt fra 23,4 til 4,6 per kamp, men scoren falt med 930 ±838 (stoppet etter 16 av 32 kamper). Samme mønster som mot referanseboter: ordrene som hoppes over er mer verdt enn tapte claims koster.

**Fart:** Alle bot-kopier i samme prosess deler nå kartsøkene (identiske poeng for hver runde, 1,2 ganger raskere kamper). Presset maskin (andre programmer) kan koste mer enn det: load var over 17 under noen målinger.

### Parametrisering og parametersveip per by (Trondheim og Bergen)
**Konfig per by.** `ai.py` har `TOWN_CONFIG` (by-id fra `match_start.map.town.id` til parametre) og `configure()`, som setter slack-margin (`DRIVE_SLACK`), stoppkost, claim-avstand, `FILL`, `JIT`, sentralitet, dispatch-ventetid og rivalmargin. Ukjente byer bruker standardverdiene. En `GB_<NAVN>`-variabel overstyrer alltid. `TOWN_CONFIG` er tom: ingen by har vist en bedre verdi.
Røyktest (trinn 0): konfigen for Oslo ble brukt, Bergen fikk standardverdiene, ingen feil og svartid p95 47 ms.

**Nøkkeltall per by** (`python3 town_stats.py --run v4-c3`, lagret i `results/town_stats.json`):

| by | noder | kanter | grad | hovedvei | snitt ordreavstand (m) | snitt til butikk (m) | score | leverte | tapte claims | ordrer/tur | kjøreruner/levering |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Kongsberg | 7 831 | 14 680 | 1,87 | 9,7 % | 1 281 | 1 992 | 20 152 | 161,8 | 31,8 | 3,12 | 14,1 |
| Bergen | 13 158 | 24 796 | 1,88 | 17,0 % | 1 622 | 2 150 | 17 881 | 141,8 | 23,2 | 3,34 | 17,1 |
| Bodø | 10 029 | 19 277 | 1,92 | 6,1 % | 1 744 | 1 697 | 20 178 | 161,0 | 22,2 | 3,33 | 14,4 |
| Grimstad | 7 852 | 15 458 | 1,97 | 15,3 % | 1 511 | 1 640 | 19 610 | 152,0 | 20,2 | 3,37 | 15,8 |
| Molde | 9 370 | 18 787 | 2,01 | 11,9 % | 2 339 | 2 474 | 20 293 | 153,8 | 21,2 | 3,28 | 15,2 |
| Oslo | 15 063 | 25 225 | 1,67 | 18,0 % | 2 125 | 2 640 | 20 036 | 149,0 | 14,8 | 3,58 | 16,3 |
| Tromsø | 10 831 | 21 091 | 1,95 | 3,1 % | 2 116 | 2 052 | 19 932 | 154,5 | 32,5 | 3,14 | 15,3 |
| Trondheim | 13 071 | 25 759 | 1,97 | 8,9 % | 1 562 | 1 834 | 20 676 | 163,5 | 21,5 | 3,41 | 14,5 |

Bergen er vanskeligst (lavest score, lengst kjøretid per levering), Trondheim lettest. Valgt for sveipen: Trondheim og Bergen (størst kontrast).

**Trinn 1 (rask screening, 250 runder, 3 seeds, 6 kamper per variant, selvspill):** ingen variant tydelig dårligere. Bergen var positiv i fire av seks (kjøretid 1,1: +859, 1,3: +635, sentralitet 1,0: +628, stoppkost 14: +552), Trondheim negativ i flere.
**Trinn 2 (full kamp, seeds 1–8):** alle fire varianter som gikk videre var klart dårligere, også i Bergen (−818 til −1 489), og stoppet tidlig. Trinn 1-signalet for Bergen var altså støy, slik korte kamper ofte er (de viser ikke sluttspill, rushtid og trafikk).
**Konklusjon:** Beste verdi er den samme i begge byer: dagens standard (M 1,2, stoppkost 10, ingen sentralitet). Ett globalt parametersett beholdes, og ingen by-konfig legges inn. Den endelige sveipen med 15 seeds per by er ikke kjørt, siden ingen kandidat overlevde trinn 2.
**Ikke testet i trinn 2:** kjøretid 1,0 (Trondheim var −566 i trinn 1, og −622 på 8-bys-testen tidligere) og claim 40.

### Determinisme og støy
**Determinisme.** Botens tidsgrense (0,35 s per runde) var klokkebasert, så to kjøringer av samme versjon ga ulike kamper. Med `GB_DETERMINISTIC=1` (standard i `benchmark.py`, av med `--realtime`)
teller grensen arbeid i stedet: 8 nye kartsøk og 10 nye ruter per runde. Hver bot teller sine egne søk, så den delte cachen ikke påvirker spillet. Samme kamp gir identiske poeng for hver runde, selv med annen cache-historikk og tung CPU-last, og
`v4-det-check` ga nøyaktig +0 mot `v4-det`. Kvaliteten er den samme (+70 ±454 mot v4-c3). Ranked bruker fortsatt klokkegrensen som sikkerhet.
**Hva som gjenstår av støy.** Standardavviket for forskjellen per kamp-par er 1 100–1 500 poeng (kaotisk divergens: en liten endring gir et helt annet forløp). Å måle mot rivalene i samme kamp (score minus rivalsnitt) hjelper ikke: standardavviket blir høyere (1 471 mot 1 150 for kjøretid 1,0), fordi rivalenes scorer også svinger.
Med 32 kamper er 2 standardfeil ca. ±450; for å se +200 (1 %) trengs ca. 170 kamper (ca. 45 minutter med dagens fart).

### v4+A-hamstre (avvist, trinn 1)
Claimer ekstra ordrer (opptil 1–3 per bil som kan claime) og holder dem ulastet i køen til neste tur, uten å plukke varer til dem. Reglene tillater claim bare mens bilen er parkert eller på vei hjem.
Trinn 1 (2 byer, seeds 1–3, 300 runder): −1 104 til −1 757, bedre på 0 av 6 i alle tre. Med 1 ekstra: 69,0 leveringer mot 74,7, claimet-men-ikke-levert 4,3 mot 0,2 (−720 poeng), ordrer per tur 3,01 mot 3,19.
Rivalenes score er uendret (9 669 mot 9 597), så hamstringen tok ikke ordrer fra dem på en måte som hjalp oss. Tapet er halvt sluttstraff (ordrer som ble hengende) og halvt færre leveringer fordi ekstra claims tar plass av batchene (maks 5 per bil).
Ikke gjort: fjerne hengende ordrer med `unassign` (5 poeng) for å fjerne sluttstraffen. Det ville tatt bort halvparten av tapet, men de færre leveringene gjenstår. Bak `GB_HOARD` (0 = av, standard).

### v3+D-sentralitet (avvist)
Per by (diff mot v3, ±2 SE): Bergen −238 ±440, Bodø −106 ±365, Grimstad −231 ±964, Kongsberg −192 ±402, Molde −54 ±341, Oslo −168 ±985, Tromsø +124 ±327, Trondheim −177 ±529.
Samlet −130 ±199 (20 av 48 par bedre). Reell kjøretid i rush er **ikke** kortere (14,77 mot 14,42 runder på veien per levering; ellers 12,02 mot 11,98), så den beholdes ikke.
Screening før den store målingen (8 byer, seeds 1–3): styrke 0,3 gav −120 ±280, styrke 1,0 gav −413 ±356.
**Hvorfor:** motorens trafikk er et tilfeldig felt per vei (en andel veier kryper, og i rush går alle veier saktere). Det finnes ingen kø ved knutepunkter, så å unngå dem gir bare lengre ruter.
Lyskryss, gangfelt og stoppskilt er allerede med i rutesøket. Koden ligger bak `GB_CENTRAL` (0 = av, standard). Det er ikke bygd A* med ALT, fordi rutesøket er raskt nok (p95 under 260 ms).

### v3+A-rivalmodell (avvist)
Tapte claim-kappløp falt fra 4,69 til 0,38 per kamp og claimet-men-ikke-levert fra 0,62 til 0,12, men scoren falt med 4 311 ±1 507 (24 par, bedre på 1). Målingen stoppet av seg selv etter halvparten av kampene.
Test på Oslo seed 1 med ulik margin (poeng, tapte claims, leveringer): margin 1 runde 14 549 / 0 / 105, margin 6 20 153 / 0 / 145, margin 12 19 337 / 3 / 137, uten filter 22 082 / 5 / 158.
**Hvorfor:** rivalenes butikker ligger nærmere mange kunder enn min, så filteret fjerner en stor del av ordrene (13 960 hopp over summert over rundene i Oslo med margin 1), og rivalen claimer langt fra alt den er nærmest.
Et tapt claim koster bare ca. en runde (bilen claimer en annen ordre neste runde), og å ha ordrer å velge mellom er mer verdt. Taket for A er lavt: 4,7 tapte claims og 0,6 claimet-men-ikke-levert per kamp.
Bak `GB_RIVAL` (av som standard). Ikke testet med `--opponents 0`, siden det ikke finnes rivaler å hoppe over da og filteret ikke har noe å gjøre.

### v3+E-dispatch (pause)
Testet med antatt ventetid 10 og 6 runder og tapsgrense 5 poeng på de lastede ordrene. Lite data (8 kamper per variant, to byer).
**Hvorfor den slo inn én gang på 37 turer** (diagnose i en full Oslo-kamp, seed 1): bare 13 vurderinger i hele kampen, siden de fleste biler allerede er fulle (4,0 av maks 5 ordrer per tur).
Av de 13 hadde bare 2 positiv gevinst (median beste gevinst −1,24 poeng per runde), og slack-grensen slapp gjennom 3. Å vente 10 runder koster de lastede ordrene i median 30,5 poeng i forsinkelse.
Slack-grensen er altså ikke for streng, og å løsne den ville gitt tap. Bak `GB_TOPUP` (av som standard).

### v3+C-forhandsplukk (pause)
Tre varianter (lager på parkeringen med 6, 10 og 21 typer, og lager nær lasteplassene 2–4, 3–5 og 4–7 steg unna), Oslo, 200 runder, 2–3 seeds. Lite data, men alle ni kjøringer ble dårligere.
**Mulig årsak:** andelen blokkerte roboter steg fra 3,7–4,5 % til 4,0–7,8 % og lastetiden fra 21–24 % til 25–35 %, mest med stort lager nær lasteplassene.
Robotene som holder lager tar plass i gangene og reduserer antall hender som kan plukke ekte ordrer. Det er ikke målt hvilke celler som blokkeres, så dette er en hypotese. Bak `GB_PREPICK` (av som standard).

**Robusthet (ikke et scoreforsøk):** `Bot.actions` fanger alle feil, logger til stderr og lar robotene vente den runden.

### Eldre forsøk (før navneregelen, Kongsberg uten motstandere)

Snitt i poeng mot versjonen før, på samme seeds. ± er to standardfeil. Bare tydelige forbedringer beholdes.

| Endring | Kamper | Resultat | Beslutning |
|---|---|---|---|
| Raske ruter (v2) | 40, Kongsberg | +460 ±208 | Beholdt |
| Planlegge og plukke neste lass mens bilen leverer, 12 ticks før hjemkomst | 8, Kongsberg | −291 ±216 | Forkastet |
| Samme, 16 / 20 / 30 / 60 ticks før | 8, Kongsberg | −517 / −611 / −1256 / −3374 | Forkastet |
| Samme, 30 ticks, der lasset kan vokse og stopp koster 10 | 6, Kongsberg | −268 ±484 | Forkastet |
| Ta ordrer inntil 60 ticks før hjemkomst (mot 20) | 8, Kongsberg | −425 ±206 | Forkastet |
| Vike til siden etter lasting og holde utgangen åpen | 10, Kongsberg | +112 ±272 | Ikke tatt inn |
| Egen lastecelle til hver robot | 40, Kongsberg | −10 ±188 | Forkastet |
| Regne et stopp i butikken som 10 ticks, ikke 1 (v3) | 40, Kongsberg | +524 ±186 | Beholdt |
| v3 i alle åtte byer | 40, 5 per by | +154 ±273 | Ikke tydelig utenfor Kongsberg |

**Hvorfor tidligere plukking ikke hjelper:** bare ca. 1,4 av rundt 9 ticks per stopp går til å vente på plukking.
Å låse ordrer tidlig gir dårligere lass, fordi bedre ordrer kommer mens bilen er ute.
