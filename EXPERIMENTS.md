# Forsøk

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
