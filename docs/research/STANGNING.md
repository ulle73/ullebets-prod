# Slå stängningsoddset

Egen modell, skild från +EV-modellen. Test numreras S1, S2 och så vidare. Varje protokoll skrivs före körningen.
Stängning betyder sista sparade oddset 30,5 till 5 minuter före avspark.

## S1 — Rör sig Unibets antal mot vårt? 2026-12-25

**Idé.** Säger lagstatistiken något som Unibet lägger in först senare, ska oddset röra sig mot vår siffra. Rörelsen är ett mindre slumpigt facit än matchens antal.

**Nytt mot 087, 100 och 117.** De krävde att exakt samma lina fanns kvar och använde V6 eller bara priser. Här mäts rörelsen i Unibets underförstådda antal, som alltid finns, och signalen är modell 135.

**Data.** Första sparade priset minst 60 minuter före avspark och minst 30 minuter före jämförelsepriset. En halvlina närmast 50 procent per match, statistik och lag/total. Modellen tränas på rörelsen till sista sparade priset i alla matcher. Bedömningen görs bara på matcher med riktig stängning.

**Mål.** log(antal vid senare pris / antal vid första pris).

**Indata, alla kända vid första priset.** log(vårt antal / Unibets antal) för samma statistik, avvikelsen mellan hemma + borta och totalen, log(timmar till avspark), prisets avstånd från 50 procent, och en konstant per statistik och lag/total.

**Metod.** Ridge med straff 1 på standardiserade indata, lika vikt per match, daglig omträning på matcher som startat före dagen, minst 100 matcher. Kontrollen har samma indata utom vår statistik. En inställning, ingen sökning.

**Krav per statistik.** Lägre kvadratfel än både "ingen rörelse" och kontrollen. Övre gränsen i parat matchintervall mot båda under noll, tvåsidigt 0,05/3. Minst 150 matcher med stängning.

**Redovisas men avgör inte.** Spel på sidan modellen tror blir billigare, bästa per match och statistik: hur ofta oddset slog stängningen på samma lina, med hur mycket, och värdet mot stängningsoddset med marginalen borträknad för hörnor.

### S1 resultat — PARTIAL

Kommando: `python scripts/offline_v2/run_closing_model.py --rebuild`. Talen är kvadratfel mot rörelsen i log(antal), i miljondelar. Matcher med riktig stängning.

| Statistik | Matcher | Ingen rörelse | Kontroll | Modell | Modell − ingen rörelse | Modell − kontroll | Krav |
|---|---:|---:|---:|---:|---|---|---|
| Hörnor | 152 | 2 370 | 2 230 | 2 010 | −350 [−560, −170] | −220 [−380, −79] | Klarat |
| Skott på mål | 150 | 4 410 | 4 250 | 3 940 | −460 [−860, −100] | −300 [−600, −41] | Klarat, knappt |
| Skott | 122 | 1 130 | 1 110 | 1 130 | −7 [−69, +57] | +19 [−33, +78] | Nej |

Bästa spelet per match mot stängningen på samma lina:

| Statistik | Spel | Slog stängningen | Sämre | Snitt | Värde utan marginal |
|---|---:|---:|---:|---|---:|
| Hörnor | 151 | 68 % | 25 % | +3,7 % [+2,6, +4,8] | −4,7 % |
| Hörnor, starkaste fjärdedelen | 38 | 79 % | 13 % | +6,0 % [+4,0, +8,3] | −2,6 % |
| Skott på mål | 57 | 56 % | 39 % | +3,0 % [+0,7, +5,4] | okänt, bara över |
| Skott | 69 | 54 % | 41 % | +2,4 % [+0,9, +4,0] | okänt, bara över |

**Försök att slå hål på det.**
- Placebo med prognosen från en slumpad match: vinsten mot kontrollen i hörnor faller från 220 till 34–65, och i skott på mål till ungefär noll. Lagstatistiken bär signalen.
- Vår sida i hörnor fick +2,5 %, motsatt sida −2,5 %. Marginalen var 8,8 % vid båda tillfällena. Vinsten är alltså ingen marginaleffekt.
- Per period: tydlig i december 2025, januari och augusti 2026. **Borta i december 2026** (20 matcher): hörnor +123 [−201, +459], skott på mål +823 [+232, +1 445], alltså sämre än ingen rörelse.
- Inget enda spel fick positivt väntat värde mot det förutsedda stängningspriset. Att slå stängningen räcker inte när marginalen är 8,8 %.

**Lärdom.** Unibet lägger in en del av lagstatistiken efter första priset. Det är den första signalen i projektet som klarat ett förutbestämt krav. Den är för liten för att ensam ge vinst, och den är inte bekräftad på de nyaste matcherna. Den kan följas på papper.

## S2 — Alla linor, räcker det till att täcka marginalen? 2026-12-25

**Idé.** S1 använde bara linan närmast 50 procent. Linor längre ut rör sig mer i procent när antalet ändras. Då kan några spel slå stängningen med mer än marginalen.

**Metod.** Samma prognos av stängningens antal som S1, ingen ny inlärning. För varje halvlina i första hämtningen med odds 1,40 till 3,50 flyttas linans sannolikhet lika mycket i logit som modellen flyttar sannolikheten på den linan. Spela när väntat odds sjunker så mycket att oddset nu är minst 5 procent högre. Ett spel per match och statistik, det med störst väntad skillnad. Tröskeln provas inte om.

**Krav.** Hörnor: snittvärdet mot stängningsoddset utan marginal ska vara över noll, med nedre 95-gränsen över noll och minst 50 spel. Skott och skott på mål har ingen undersida och kan bara redovisas mot stängningsoddset.

## S3 — Alla hämtningar och senaste rörelsen, 2026-12-25

**Idé.** Fler beslutstillfällen ger mer träning, och en rörelse som börjat kan fortsätta.

**Nytt mot 087.** 087 förutsåg nästa odds på samma lina utan lagstatistik. Här är målet stängningens antal, med vår statistik och 1 530 matcher.

**Metod.** Som S1, men alla hämtningar minst 60 minuter före avspark, med indata som i S1 plus förändringen sedan första hämtningen och sedan den förra. Lika vikt per match. Bara matcher som startat före dagen tränar. Bedöms på matcher med riktig stängning, i två lägen: hämtningar 60 minuter till 12 timmar före, och 12 till 72 timmar före.

**Krav per statistik och läge.** Lägre kvadratfel än både ingen rörelse och S3 utan vår statistik, övre gränsen under noll vid 0,05/6, minst 150 matcher.

### S2 resultat — REJECTED

| Statistik | Spel | Slog stängningen | Snitt mot stängningen | Utan marginal, proportionell | Utan marginal, potens |
|---|---:|---:|---|---|---|
| Hörnor | 39 | 74 % | +9,8 % [+6,8, +12,9] | +0,7 % [−2,1, +3,6] | −6,7 % [−10,1, −3,3] |
| Skott på mål | 20 | 45 % | +4,4 % [+0,1, +9,4] | | |

För få spel, och nedre gränsen under noll. Medianoddset var 3,00. Den proportionella metoden överskattar värdet på höga odds. Med potensmetoden försvinner det helt.

**Lärdom.** Räkna alltid bort marginalen på två sätt när oddsen är höga. Vi slår stängningen, men inte marginalen.

### S3 resultat — PARTIAL

Miljondelar, modell minus jämförelse.

| Statistik, tid före match | Matcher | Mot ingen rörelse | Mot samma utan vår statistik | Krav |
|---|---:|---|---|---|
| Hörnor 12–72 h | 151 | −164 [−295, −51] | −101 [−178, −29] | Klarat |
| Skott på mål 12–72 h | 151 | −345 [−592, −124] | −267 [−463, −104] | Klarat |
| Skott 12–72 h | 67 | −31 [−126, +88] | −52 [−114, +1] | För få matcher |
| Hörnor 1–12 h | 118 | +44 [−15, +111] | +16 [−31, +66] | Nej |
| Skott på mål 1–12 h | 118 | +169 [+17, +344] | +133 [−8, +296] | Nej |
| Skott 1–12 h | 104 | +37 [−7, +90] | +31 [−14, +86] | Nej |

**Lärdom.** Rörelsen mot vår siffra sker tidigare än 12 timmar före match. Närmare avspark finns inget kvar att hämta. S1 till S3 använder delvis samma matcher och är inte oberoende bevis.

## S4 — Slår +EV-spelen stängningen? 2026-12-25

**Idé.** +EV-modellens spel på första oddset (samma som 136) bör slå stängningen om deras värde är verkligt. Stängningsmodellen bör kunna sortera bort de som inte gör det.

**Metod.** 135 med kalibrering på första priser, framåt i tiden. Bästa positiva EV per match och statistik. Jämför oddset med samma lina vid stängning. Dela spelen efter om S1 väntar rörelse åt spelets håll eller inte. Ingen ny inlärning och ingen tröskel.

**Krav.** Spelen där båda håller med ska slå stängningen med mer än de andra, med nedre 95-gränsen för skillnaden över noll och minst 50 spel per grupp. Avkastning redovisas men avgör inte.

### S4 resultat — REJECTED, men viktig lärdom

Kravet gick inte att pröva: modellerna var överens om 1 115 av 1 126 spel.

| Spel på första oddset | Spel | Vår EV | Avkastning [95 %] | Med stängning | Slog stängningen | Snitt |
|---|---:|---:|---|---:|---:|---|
| Hörnor | 678 | +2,1 % | −9,2 % [−16,3, −2,2] | 79 | 70 % | +4,7 % [+3,1, +6,3] |
| Skott på mål | 190 | +7,0 % | +11,8 % [−3,1, +25,8] | 5 | | |
| Skott | 247 | +10,9 % | +7,8 % [−4,4, +20,0] | 11 | 45 % | +1,7 % [−1,8, +5,7] |

Historisk genomgång på redan använda matcher, inget bevis framåt.

**Lärdom.**
- Stängningsmodellen och +EV-modellen är samma signal. Två spelspår skulle visa samma spel två gånger.
- Hörnor slår stängningen men förlorar ändå, för fördelen är mindre än marginalen. Vår EV på hörnor är alltså för hög.
- Stängningsoddset används därför som snabbt facit på varje spel, inte som ett eget spår.

## Visning på sajten, 2026-12-25

S1 visas som jämförelse på `/spel?visa=stangning` och `/modell`, med samma kod som testet (`ev_model/closing_move.py`). Ett tips per match och statistik vid första priset. Det är inget eget spelspår, S4 gäller.

Repetition på de senaste nio dagarnas matcher, med en modell som redan tränat på dem: slog 20, samma 6, sämre 23, linan borta 5. Alltså 41 procent av 49, klart under testets 62 procent (171 av 277). Det stämmer med S1, där signalen saknades i december 2026. Skarpa tips finns inte ännu.
