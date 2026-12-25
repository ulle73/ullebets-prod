# Plan: självlärande modell för skott, skott på mål och hörnor

Datum: 2026-12-25. Status: FÖRSLAG, inget är byggt. Alla spel är virtuella.

## Mål

En modell som uppdaterar sig efter varje spelad match, prövar nya versioner av
sig själv på kommande matcher och bara föreslår spel när den har visat att den
slår oddsen. Hittar den ingen fördel ska den föreslå noll spel.

## Utgångsläge

Mätt i `ullebets_v2` 2026-12-25 om inget annat anges.

- 1 186 matcher har lagstatistik. 550 har även odds före avspark på hörnor och
  skott på mål, 525 på skott. Bara 66 (65 för skott) har dessutom ett pris
  4–31 minuter före avspark.
- Den gamla databasen `app` har mycket mer. `teamstats` innehåller 6 305 matcher
  med hörnor, skott och skott på mål per halvlek från december 2023, varav 3 330
  även med skottkartor. `unibet-backtest` har oddshistorik före avspark för 1 121
  av dem, från november 2025.
- Tillsammans med V2 blir det cirka 1 590 matcher med odds och statistik. 314 av
  dem har en hämtning 4–31 minuter före avspark. För de gamla matcherna är det
  räknat per match, inte per marknad och lina.
- Dagens omträning (078, 079, 097) justerar en till fyra vikter ovanpå den
  låsta modellen V6. För hörnor är vikten på V6 noll.
- Skott och skott på mål har bara överodds. Blint spel på sista priset gav
  ungefär −3 till −4 %. Hörnor har 9–11 % marginal.
- Startelvor gick att hämta från tre av fyra testade källor för en färdigspelad
  match. När de blir tillgängliga före avspark är UNPROVEN.
- Troligaste orsaken till stoppet i november: GitHub stänger av schemalagda jobb
  i publika repon efter 60 dagar utan aktivitet. Repot är publikt, det var
  nästan inga commits efter 6 september och åtta jobb har fortfarande status
  `disabled_inactivity`. **Det kan hända igen omkring 21 februari 2027** om
  inget händer i repot efter 23 december.
  Källa: [GitHub Docs](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows).

## Så ska modellen fungera

Tre lager, i den här ordningen:

1. **Antalsmodell.** Förutsäger hur många skott, skott på mål och hörnor varje
   lag får. Bygger på anfall, försvar, hemma/borta, liga och matchens ålder.
   Skott på mål modelleras som en andel av skotten. Lag med få matcher dras mot
   ligans snitt. Resultatet är en hel sannolikhetsfördelning, så alla linor får
   ett svar från samma modell.
2. **Ny information.** Justerar antalet efter startelva (hur stor del av lagets
   skott som saknas), vila och domare. Varje del kan stängas av och mätas för sig.
3. **Marknadslager.** Utgår från oddsen, korrigerade för marginal, och flyttar
   sannolikheten mot vår modell bara så mycket som historiken motiverar.
   Utan bevisad nytta blir vikten noll och inga spel föreslås.

Ett virtuellt spel skapas först när EV är positivt även vid modellens försiktiga
sannolikhet, alltså efter avdrag för osäkerhet. Högst ett spel per match och marknad.

## Så lär den sig

| När | Vad som händer | Automatiskt |
|---|---|---|
| Efter varje rättad match | Lagens styrka uppdateras. Prognosen jämförs med utfall och slutodds. | Ja |
| Varje vecka | Hela modellen tränas om. Resultatet blir en utmanare. | Ja |
| Varje ny match | Mästare och utmanare räknar på exakt samma odds före avspark. | Ja |
| När kraven är uppfyllda | Utmanaren blir mästare. Den gamla sparas och kan återställas. | Ja |
| När mästaren blir sämre än oddsen | Spelförslagen stoppas. Inlärningen fortsätter. | Ja |
| Vid ny datakälla eller modelltyp | Ny utmanare registreras med regler i förväg. | Nej, beslut krävs |

Modellen lär av två facit. **Utfallet** visar vad som hände men är brusigt.
**Slutoddset** är ett stabilare mått på om vi såg något före Unibet. De sparas
och redovisas var för sig.

### Tre skilda nivåer av godkännande

1. **Ny mästare i testläge:** lägre prognosfel än nuvarande mästare på minst 100
   gemensamma nya matcher, med ett test som tål att vi tittar löpande. Högst en
   aktiv utmanare per marknad.
2. **Visas som +EV:** bättre prognos än oddsen, slutodds på minst 80 % av valen,
   CLV som även täcker den uppskattade marginalen, positiv undre gräns för
   avkastningen och minst 300 val på 150 matcher. Befintliga spärrar gäller.
3. **Riktiga pengar:** ingår inte. Kräver alltid ett eget beslut av ägaren.

## Genomförande

### Steg 1. Säkra datan

- Skydda schemat mot 60-dagarsregeln och larma utanför GitHub, så att larmet
  fungerar även när GitHub-jobben är avstängda.
- Daglig kontroll per match: odds, sista pris, statistik och rättning.
- Mät om sista hämtningen håller tiden. Om inte, flytta bara den till en liten
  tjänst som alltid är igång. Kostnad tas fram innan beslut.
- Bygg en återskapbar träningsfil av `app` och V2 tillsammans. `app` läses bara.
  Ta bort dubbletter och felmärkta marknader och spara källa och hämtningstid per rad.

**Läge 2026-12-25:** skyddet, kontrollen och träningsfilen är byggda och
publicerade. Ett testlarm öppnades och stängdes som det skulle. Larmet utanför GitHub körs i n8n
var 30:e minut och skriver i Discord. Mätningen av sista hämtningen har inte börjat.

**Klart när:** 14 dagar i rad med minst 95 % av matcherna med odds som också har
pris 5–30 minuter före avspark, och ett provocerat stopp har gett larm.

### Steg 2. Startelvor

- Ny insamling från cirka 75 minuter före avspark tills startelvan är bekräftad.
- Spara råsvar och exakt hämtningstid. Hämta odds direkt efter.
- Mät hur tidigt startelvan kommer och om oddsen rör sig efteråt.
- Undersök odds från fler bolag: källa, täckning för skott och pris.

**Klart när:** minst 90 % av matcherna i en liga har bekräftad startelva och ett
nytt odds före avspark. Klarar ingen liga det stryks startelvan ur planen.

**Läge 2026-12-25:** insamlingen är byggd, testad och publicerad. Två
källor anger om startelvan är bekräftad. Ingen bekräftad startelva har ännu
hämtats före avspark. Odds från fler bolag är inte undersökt. Hämtning av domare
är byggd och testad men inte publicerad.

### Steg 3. Antalsmodellen

- Bygg lager 1 och återanvänd det som redan är testat i `team_strength.py`,
  `team_memory.py` och `count_distribution.py`.
- Återspela historiken dag för dag med bara det som var känt då.
- Historiken används för att hitta fel och välja bort dåliga versioner. Den får
  inte användas för att hävda en fördel, eftersom 133 experiment redan prövats
  på till stor del samma matcher.

**Klart när:** sannolikheterna är rimligt kalibrerade, prognosen är bättre än
ligasnitt och V6, och en oberoende omräkning ger samma siffror.

### Steg 4. Inlärningsslingan

- Versionerade modeller med pekare till mästare, utmanare och föregående mästare.
- Daglig uppdatering, veckovis omträning, automatiskt byte, broms och återställning.
- Egna collections i `ullebets_v2`. Låsta rader och 078, 079 och 097 rörs inte,
  utan fortsätter som jämförelse.
- Tester för framtidsläckage, dubbla rättningar, saknad data och avbrutna jobb.

**Klart när:** en konstgjord bättre modell blir mästare, en sämre stoppas och
en körning som avbryts kan fortsätta utan dubbletter.

### Steg 5. Skarpt test på nya matcher

- Lås regler och kod före första matchen.
- Ordning: skott på mål, skott, därefter hörnor. Hörnor kör i bakgrunden.
- Kort veckorapport på svenska: datatäckning, prognosfel, CLV, avkastning och
  vilken modell som är mästare.

## Tid

Matcherna är flaskhalsen, inte bygget. September och oktober hade 185 respektive
231 matcher med statistik, alltså omkring 200 i månaden i de sju ligorna.

- 100 gemensamma matcher till första möjliga modellbyte: cirka 2–4 veckor i full säsong.
- 300 matcher till en första läsning av CLV: cirka 6–8 veckor i full säsong.
- Att bevisa en verklig fördel på 5 % i avkastning kräver ungefär 2 800 oberoende
  spel. Med ett spel per match i dagens ligor tar det över ett år.

Fler ligor är det enda som kortar tiden utan att sänka kraven. Det prövas efter
steg 1, om Unibet har skottodds där.

## När vi slutar

- Startelvan stryks om den inte förbättrar prognosen på 300 kompletta matcher.
- En marknad pausas om CLV inte täcker marginalen efter 600 kompletta matcher.
- Inga nya filter läggs till i efterhand för att rädda ett dåligt resultat.

## Risker

- **Det kanske inte finns någon fördel.** Planen är byggd för att visa det billigt.
- **Unibets slutodds är inget perfekt facit.** Därför undersöks fler bolag i steg 2.
- **Enkelsidiga skottodds** gör marginalen till en uppskattning, inte ett mått.
- **Repot är publikt.** Kod, modeller och resultat i repot kan läsas av alla.
  Byts det till privat försvinner 60-dagarsregeln, men GitHub-minuterna blir begränsade.
- **RapidAPI-kvoten.** Startelvor ger fler anrop. Vissa nycklar svarar redan 429.

## Beslut som behövs

1. Ska repot vara publikt eller privat?
2. Får sista oddshämtningen kosta lite per månad om GitHub inte håller tiden?
