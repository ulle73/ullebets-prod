# Överlämning till nästa AI · 23 december 2026 kl. 09.17 svensk tid

## Fortsätt med exakt samma mål

> Hitta den bästa långsiktigt vinnande pre-match-modellen för skott, skott på mål eller hörnor, oavsett period och lag.
>
> Utnyttja hela potentialen i all tillgänglig statistik, inklusive komplexa samband, kombinationer och tidigare outforskade mönster.
>
> Arbeta autonomt med full frihet i metodvalet. Målet är en verifierbar statistisk fördel mot Unibets odds som uppfyller repots befintliga godkännandekrav.
>
> Nöj dig inte med tillfällig historisk lönsamhet, kompromissa inte med godkännandekraven och ge inte upp så länge relevanta möjligheter återstår.

**Målet är inte uppnått.** Användaren bad om omedelbar överlämning på grund av låg kvot. Inga lokala körningar behöver återupptas. Endast virtuella spel. Svara på svenska. Ge korta löpande uppdateringar och använd en enkel checklista. Användaren vill inte behöva starta varje del manuellt.

## Startpunkt

Repo `C:\dev\ullebets-prod`. Arbetet 134–136 ligger på `codex/archive-count-distribution`, utgående från `main` vid `c359817` (130–133). Kontrollera aktuell gren och Git-historik. Använd överlämningscommitten som innehåller den här filen. Vid skrivandet hade inga ändringar från 134–136 publicerats på main. Lämna den orelaterade katalogen `.playwright-cli/` orörd. Lokala data under `data/v2/research_NNN/` är inte incheckade. Fortsätt helst i samma arbetskopia.

Följ global och lokal AGENTS.md. Läs i ordning hela [arbetsloggen](work-log.md), [beredskapslistan](app-readiness-checklist.md), [modellprotokollen](ev-model-experiments.md) och [driftbevisen](v2-backend-verification-status.md). Kör sedan `git status --short --branch`, kontrollera .codegraph och använd CodeGraph. [Kort svensk checklista](modell-checklista.md). Uppdatera loggen och relevanta dokument vid varje ny verifiering. Registrera nya hypoteser och beslutskriterier före resultatanalys. Kör inte om gamla experiment utan ändrat underlag eller ny hypotes.

## Klart och begränsningar

- [x] Automatiska GitHub-jobb för matcher, odds, EV per pris, stängningsbevakning och rättning finns. Verifiering av en hel ny livscykel efter senaste rättningarna återstår.
- [x] `totalShots` är skott, tidigare `totalShotsOnGoal`. `shotsOnGoal` är skott på mål. `cornerKicks` är hörnor. Behåll äldre träningskolumner i frysta artefakter. 2 110 felaktiga ögonblicksbilder har undantagits. Använd `excluded_snapshot_keys()` för både beslut och stängningar.
- [x] Historik 089 har 5 828 verifierade matcher. 091 har 567 verifierade senare matcher. 099 ger historiska priser. 081/082 är prisunderlaget för de senare historiska testerna. Använd endast giltiga V6-rader inom modellens domän. Behandla saknade resultat som okända.
- [x] 130–133 prövade variation relativt pris, täta skott, gemensamma motståndare och osäkerhet. Inget av 723 val i 132 behöll positivt EV i känslighetstest 133.
- [x] 134 tränade 15 fördelningar på 5 112 matcher. Lägre osäkerhet på 660/662 jämförbara val, men rena statistikmodellen förlorade mot pris på alla fem marknader. 135 prövade beroendet mellan tre samtidiga marknader. 164 rättade matcher per mål, ingen modell godkänd.
- [x] 136 är senaste avslutade experimentet. Vid omträning före 1 november 2025 gav skott bättre Brier men noll positiva val. Hörnor första halvlek gav −1,21 % på 468 val. Alla fem underkändes. 844 V2-tester passerade. Se exakta kommandon och tabeller i arbetsloggen och modellprotokollen. Inget experiment 137 är registrerat.

## Gör detta först

1. Kontrollera `gh run list --workflow v2-odds-scheduler.yml -L 10` och nya råkvitton i V2. Senaste observerade lyckade schemakörning var 51276582516 kl. 07.30 UTC. Starta inte dubbletter. Vid senaste läsningen fanns 18 kommande matcher inom sju dagar.
2. **Här slutade arbetet.** Fem nya T_MINUS_3D-kvitton med 254 lagrade priser efter kl. 01 UTC den 23 december har räknats. Full kontroll av de fem återstår. Match-ID 16363736, 16363737, 16363740 och 16363743 kl. 03.39 UTC samt 16363738 kl. 06.19 UTC. 183 hörnor, 71 skott på mål, noll totala skott. Två tidigare matcher 16541571 och 16363733 har redan kontrollerats på första priset. Se driftbevisen. För de fem nya, jämför hash, lagorientering, starttid och `map_unibet_odds` med exakt snapshot inklusive period, sida, lina och odds. Kontrollera `audit_forward_score_docs`, EV = sannolikhet × odds − 1, modellernas träningstid före priset, 097-referensen och att inga felaktiga intervall släppts in.
3. Följ kommande T_MINUS_2D och senare prisändringar på samma matcher. Tidigaste väntade tvådygnsfönstret för 16541571 öppnar cirka 23 december 20.40 UTC. Kontrollera faktisk schemaläggning. Första matchstart 26 december 08.40 UTC. Verifiera första nya totalShots-priserna och 079/097-prognoserna. Kontrollera senare exakt T_MINUS_10M på samma erbjudande, period, lag, lina och sida, sedan rättning med nya råkvitton. Blanda inte ihop CLV på orättade val med resultat på andra val.
4. 097 är fryst prospektiv skuggjämförelse. Vid kontrollen fanns 120 hörnobservationer och 18 skott-på-mål-observationer för 097. Träningsstödet för totalShots var bara 18 rader från två matcher. Se experiment 097, 118, 126. Uppdatera evidens på nya matcher utan att ändra frysta modeller eller bakdatera priser.
5. Nästa forskningsfråga är varför arkivets skottprognos i 136 slår priset i Brier utan att ge ett enda positivt val och varför detta inte håller i 134. Pröva först en förregistrerad diagnos av samma öppningsprisregel, spridning mellan implicerad och prognostiserad sannolikhet, ensidigt påslag och ligatäckning i båda perioderna. Använd sparade prognoser. Hitta inte på underodds. Undvik att anpassa urval efter observerad vinst. Den här diagnosen är ett förslag och ännu inte utförd.

## Oförändrade krav

097 kräver minst 300 rättade positiva EV-observationer på 150 matcher, lägre Brier än samtliga relevanta jämförelser, positiv genomsnittlig officiell CLV med minst 80 % täckning på tidigare val, positiv nedre 95-procentsgräns för matchklustrad ROI och justerat ensidigt p under 0,05 med minst 458 jämförelser eller större slutlig familj. Dessutom rena kontroller, oberoende bekräftelse och manuell granskning. Följ varje fryst modells egna krav, inklusive striktare gränser där de gäller. Ingen automatisk aktivering. Historiska tester kvalificerar aldrig en modell på egen hand.

Databas endast via V2Config och ensure_v2_database. V2-skrivningar måste stoppas om MONGODB_DB inte är ullebets_v2. app och ullebets_unibet är skrivskyddade referenser. Rådata, frysta prognoser, utfall, artefakter och policyregister får inte skrivas om. Inga hemligheter i dokumenten.
