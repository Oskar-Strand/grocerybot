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
| v3+D-sentralitet | v3 | Rutene unngår knutepunkter (betweenness, 24 kilder, styrke 0,3, ×1,5 i rush, ikke nær stoppet) | 8 byer, seeds 1–6, 48 kamper, 2 rivaler | −130 ±199. Rush-kjøretid 14,77 mot 14,42 runder per levering | avvist | – |
| v3+E-dispatch | v3 | En parkert bil med full last tar med én ekstra ordre og venter på den | Oslo + Bergen, seeds 1–4, 8 kamper per variant, 2 rivaler | +105 ±473 (vent 10), −224 ±675 (vent 6) | pause | – |
| v3+C-forhandsplukk | v3 | Ledige roboter holder én vare av hver type klar (EWMA-rangert) | Oslo, 200 runder, seeds 1–3, 3 kamper per variant, 2 rivaler | snitt 5 073–5 197 mot 5 616 uten (−419 til −543) | pause | – |
| v3+A-rivalmodell | v3 | Hopper over åpne ordrer der en rival som kan claime nå er nærmere kunden enn oss (kjøretid fra butikk, margin 1 runde) | 8 byer, seeds 1–3, 24 kamper (stoppet tidlig), 2 rivaler | −4 311 ±1 507. Tapte claims 0,38 mot 4,69 per kamp | avvist | – |

**Støygulv:** Botens tidsbudsjett (0,35 s per runde) er klokkebasert, så to kjøringer av samme versjon er ikke identiske
(29 av 48 kamper ble like). Forskjeller under ca. ±150 poeng samlet kan ikke skilles fra støy.

## Detaljer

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
