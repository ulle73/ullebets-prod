# Ullebets – vägen till en vinnande modell

Lägesbild 23 december 2026. **Ingen modell har visat en säker fördel mot Unibet.** Alla insatser är virtuella.

**[Överlämning till nästa AI med mål, nuläge och nästa steg](AI-HANDOFF.md)**

## Kort checklista

- [x] Hämta matcher och odds automatiskt och räkna om EV vid nya priser.
- [x] Rätta lagkoppling och tidsperiod. Undanta 2 110 felmärkta odds från ny träning och jämförelser.
- [x] Verifiera 71 odds och 231 modellprognoser på två nya matcher efter rättningen.
- [x] Testa självlärande viktning i två perioder. Ingen av fem marknader klarade kraven.
- [x] Testa hur känsliga de 723 valen i modell 132 är för osäkerhet i modellens vikter. Inget behöll positivt EV i [test 133](ev-model-experiments.md).
- [x] Träna fördelningar för hemma, borta och totalt på 5 112 matcher i [test 134](ev-model-experiments.md). Lägre osäkerhet räckte inte för att slå oddsen.
- [x] Återskapat laghistoriken i test 139. I jämförbara grupper steg den viktade åldern från 36,74 till 58,46 dagar. Orsaken till prognosförsämringen är fortfarande oklar.
- [x] Jämfört samma ligor och tidsfönster i test 138. Cirka 64 % av skillnaden i prognosförbättring kvarstod. Bara 136 nyare rättade matcher var jämförbara.
- [x] Förklarat varför test 136 gav bättre prognoser för skott utan positiva spel. I [test 137](ev-model-experiments.md) stod en allmän sänkning av sannolikheterna för 88 % av förbättringen. I den nyare perioden försämrade de individuella justeringarna prognoserna.
- [x] Pröva arkivmodellen på en äldre period i test 136. Samtliga fem marknader underkändes.
- [x] Kontrollerat 254 nya priser på fem matcher, 525 frysta och 210 adaptiva prognoser. Se även [försöksregistret](experiment-index.md).
- [ ] Verifiera nästa prisuppdatering, totala skott, stängningsodds och rättning på nya matcher.
- [ ] Visa en oberoende statistisk fördel mot Unibet enligt [godkännandekraven](#kvar-i-prioriterad-ordning).

## Självlärande viktning över två perioder

Den självlärande modellen i [test 127](ev-model-experiments.md) vägde om oddsen och lagens korta och långa historik varje dag. Tabellen visar virtuell avkastning och antal rättade val. Varje modell kunde välja högst ett spel per match och marknad.

| Marknad | Äldre period | Nyare period |
|---|---:|---:|
| Skott | −14,31 % på 29 | −2,44 % på 111 |
| Skott på mål | −31,36 % på 74 | +15,57 % på 196 |
| Hörnor, hela matchen | +2,36 % på 87 | −41,26 % på 43 |
| Hörnor, första halvlek | −42,10 % på 61 | −8,27 % på 41 |
| Hörnor, andra halvlek | −16,64 % på 74 | −19,37 % på 43 |

Oddsen gav bättre sannolikheter för alla fem marknader i den nyare perioden. Där hade bara 10 av 434 rättade val ett verifierat stängningsodds. [Test 128](ev-model-experiments.md) hittade heller ingen motsägelse mellan samtidiga lagpriser och matchtotaler på 16 713 hörnlinor.

I [test 129](ev-model-experiments.md) fick modellen också veta hur nyligen Unibet hade ändrat varje pris. Prognoserna blev sämre på samtliga tre helmatchsmarknader. Skott på mål gav +6,56 % på 227 val med ett 95-procentigt intervall från −7,07 % till +20,44 %.

I [test 130](ev-model-experiments.md) undersökte jag om vissa lag oftare får extremt höga eller låga utfall jämfört med vad oddsen antyder. Alla fem marknader gav förlust i båda perioderna. Av 609 rättade val i V2 hade bara tre ett jämförbart slutodds.

I [test 131](ev-model-experiments.md) mätte jag hur ofta lagen skjuter igen inom tio sekunder. Skott på mål gav +1,80 % på 215 val, men osäkerhetsintervallet gick från −12,09 % till +15,57 %. Oddsen gav bättre prognoser på alla fem marknader. Av de 859 rättade valen hade inget ett verifierat slutodds.

I [test 132](ev-model-experiments.md) jämförde jag lagens prestationer mot samma motståndare i samma hemma- eller bortaroll. Hörnor i andra halvlek gav +2,06 % på 181 val i den nyare perioden och −12,21 % på 317 val i den äldre. Den enklare modellen utan den här jämförelsen gav något bättre sannolikheter för den marknaden i båda perioderna.

I [test 135](ev-model-experiments.md) använde jag två samtidiga odds för att justera prognosen för den tredje marknaden. Skott gav +9,86 % på sju rättade val. Skott på mål gav +0,13 % på 164 val. Inget av dessa val hade ett verifierat slutodds. De 19 jämförbara slutoddsen för skott på mål gällde andra val som saknade godkänd rättning.

## Detaljer om drift och datakvalitet

- [x] Hämta matcher och odds, räkna om EV och spara prisutvecklingen automatiskt.
- [x] Skilja på skott (`totalShots`, tidigare `totalShotsOnGoal`), skott på mål (`shotsOnGoal`) och hörnor (`cornerKicks`).
- [x] Jämföra tidigare priser med samma spel nära avspark och rätta efter matchen.
- [x] Återställa 21 matcher och verifiera 378 värdepar i uppdaterade lagprofiler.
- [x] Dela upp rapporterna per skottyp och hörnperiod och kontrollera att uppdelningen fungerar i drift.
- [x] Testa spelstil, variation mellan matcher och matchtäthet på två perioder med olika matcher.
- [x] Skydda låsta rättningar vid ändrad statistik. Aston Villas skott ändrades från 8 till 9 mot Chelsea. Alla 844 berörda rader ligger kvar med sin ursprungliga rättning. Övriga marknader kunde behandlas.
- [x] Verifiera att rättningen fortsätter i drift efter en ändring hos källan. Tre uppdaterade matcher har nu gemensam tidsstämpel för råsvar och resultat.
- [x] Återskapa skottmodellen 097 efter båda källrättningarna. Skott på mål har 903 priser på 123 matcher. Totala skott har 18 priser på två matcher och står för 1,70 % av träningsvikten.
- [x] Testa om det exakta slutantalet förbättrar prognosen jämfört med enbart över eller under. Ingen av fem marknader klarade kraven i [test 119](ev-model-experiments.md).
- [x] Kontrollera laghistoriken för 15 kommande matcher. Alla har uppgifter för båda lagen i rätt roll. Nio har minst fem matcher per lag i rollen.
- [x] Pröva längre laghistorik på två perioder och mäta hur mycket saknade rättningar kan påverka resultatet. Modellen underkändes.
- [x] Testa träning med enbart första oddsen och jämföra med samtliga prisuppdateringar på samma matcher. Ingen variant slog oddsens sannolikheter.
- [x] Stoppa odds för 5 eller 15 minuter från att räknas som helmatch. Undanta 1 949 felmärkta prisrader från ny träning och jämförelser. Låsta resultat är oförändrade.
- [x] Skilja lagodds från matchtotaler med Unibets marknads-ID. Ytterligare 161 felmärkta rader i matcher med Sydney FC och Inter har identifierats. Totalt undantas 2 110 odds.
- [x] Kontrollera stängningsodds i [test 124](ev-model-experiments.md). Efter båda källrättningarna hade bara 8 av 704 rättade val ett verifierat stängningsodds.
- [x] Verifiera den nya hämtningen av 19 hörnpriser och 84 modellprognoser för Western Sydney Wanderers mot Newcastle Jets. Ingen av de två omtränade hörnmodellerna hittade positivt EV.
- [x] Verifiera 15 odds på skott på mål och 37 hörnpriser i Aston Villa–Leeds. Alla 42 prognoser från de omtränade modellerna stämde vid kontroll.
- [x] Träna om test 120 och 123 utan felmärkta odds. Skott på mål gav som mest +21,84 % på 162 historiska val. Ingen av de fyra modellerna slog oddsens träffsäkerhet i [test 125](ev-model-experiments.md).
- [x] Förklara skillnaden mellan skottmodellerna för Aston Villa–Leeds. Den beror främst på att 19 tidigare matcher saknar verifierbart råsvar vid rättningstillfället.
- [x] Testa en modell som lär sig vikta odds och laghistorik varje dag. Den underkändes i båda perioderna på samtliga fem marknader.
- [ ] Kontrollera nästa prisuppdatering, nya odds på totala skott och stängningsodds på samma lina.
- [ ] Kontrollera råsvar, tidsstämpel och utfall vid första rättningen av en ny match.
- [ ] Visa att en låst modell slår oddsen på nya matcher med tillräcklig CLV och statistisk säkerhet.

## Äldre jämförelse före källrättningarna

Tabellen visar ursprungliga historiska resultat i test 115 med matchtäthet och spelstil. Resultat före test 125 kan påverkas av felmärkta priser. De sparas för spårbarhet.

| Marknad | Dec 2025–maj 2026 | Aug–dec 2026 | Bedömning |
|---|---:|---:|---|
| Skott | +28,29 % på 14 | −0,12 % på 98 | Något bättre prognoser i båda perioderna. För få val och osäker avkastning. |
| Skott på mål | −17,85 % på 118 | +10,24 % på 213 | Resultatet bytte tecken. Den senare perioden har ett 95-procentigt intervall från −3,57 % till +24,52 %. |
| Hörnor | −8,08 % på 528 | −5,18 % på 211 | Förlust i båda perioderna. |

Det äldre arkivet använder uppskattad tid för när resultaten fanns tillgängliga och de första oddsen. I den senare perioden finns fler prisuppdateringar. Inget rättat val i den senare perioden hade verifierat stängningsodds i detta test. [Detaljer och övriga experiment](ev-model-experiments.md).


**Kontroll med samma tidsfönster.** I test 117 jämfördes första priset 36–84 timmar före avspark. Skott på mål gav −5,82 % på 170 äldre val och −7,64 % på 104 nyare. Hörnor gav −3,01 % respektive −7,15 %. För totala skott återstod bara ett nyare val.

## Genomförda kontroller i tidsordning

- [x] Hämta kommande matcher och odds automatiskt. Reservjobb minskar risken vid förseningar. Den 20 december fick 17 av 18 matcher odds. Adelaide hade redan startat när insamlingen kom igång.
- [x] Räkna om EV vid nya priser med fem fasta ML-modeller där marknaden stöds.
- [x] Visa pris, sannolikhet, EV, stängningsodds och utfall under **Lag & odds**.
- [x] Jämför tidigare priser mot samma lina nära avspark. Uteslut jämförelser med det egna stängningspriset.
- [x] Rätta prognoser med slutlig matchstatistik. Återhämtningen rättade 11 702 äldre rader på fyra matcher.
- [x] Uppdatera modeller för hörnor och skott automatiskt. Skott på mål har gått igenom hela flödet.
- [x] Rätta gamla lagprofiler, tidsgränser och saknad historik för totala skott vid nya prognoser.
- [x] Särredovisa prisobservationer, spelmarknader och matcher. Visa modellernas fem granskningskrav under **Modell**.
- [x] Träna och testa flersäsongsmodellen 080 på tidigare lagstatistik. Den tar hänsyn till motstånd, hemma/borta och hur gammal matchen är. Den gav bättre sannolikheter än V6 i testet.
- [x] Testa om skillnaden mellan lagens odds och oddset för matchens totalsiffra ger en fördel. Alla tre heltidstester i 081 föll på jämförelsen mot oddsen.
- [x] Testa om lagens fördelning av hörnor mellan halvlekarna hjälper. Modell 082 gav inget positivt EV på 3 502 priser.
- [x] Koppla spelaroddsen till rätt lag. Modell 083 gav +5,79 % på 241 virtuella spel för skott på mål och −20,54 % på 98 för skott. Båda förlorade jämförelsen mot oddsen och mot modellen utan spelarpriser.
- [x] Testa oddsen på vilket lag som får flest hörnor eller skott på mål. Modell 084 gav −11,07 % på hörnor och −9,69 % på skott på mål.
- [x] Testa hela sannolikhetskurvan för alternativa linor. Modell 085 gav 19 virtuella hörnspel med −21,79 % avkastning. Den hittade inga positiva spel för skott eller skott på mål.
- [x] Testa lagens skott vid ledning, oavgjort och underläge. Modell 086 gav −1,93 % för skott på mål och −14,82 % för totala skott.
- [x] Förutsäga nästa odds på samma lina. I 087 var förbättringen osäker på alla tre marknaderna. Hörnor gav −24,87 % på 38 virtuella spel. Skott och skott på mål gav ett spel vardera.
- [x] Testa träffsäkerhet mot samtidiga odds i 088. Skott på mål gav +3,98 % på 175 virtuella spel. Alla skott gav −18,78 % på 83 spel. Båda förlorade mot jämförelsemodellen.
- [x] Utesluta 73 matcher med motstridiga siffror i 088. Äldre resultat från 080 och modeller som använder dess lagstyrka kan påverkas.

- [x] Jämföra 16 253 källposter. Med 5 828 verifierade historiska matcher i 089 gav den omtränade lagstyrkemodellen −2,09 % per positivt EV-pris. Flera priser kan gälla samma spel.

- [x] Testa matchvinnare och mållina som indata i 090. Skott på mål gav +4,62 % på 226 virtuella spel. Bara 9 av 222 tidiga spel hade giltig CLV. Alla tre marknaderna fick sämre sannolikheter än oddsen.

- [x] Jämföra 630 V2-matcher med rådata. 567 klarade samtliga kontroller. 63 används inte i nästa träning.
- [x] Testa att samma matchsvar kan sparas vid två olika hämtningar och att en ofullständig halvlek stoppas.

- [x] Träna sex modeller på 10 114 lagobservationer i 092. Skott på mål gav +0,05 % på 226 virtuella spel. Ingen av marknaderna klarade kraven.
- [x] Mäta CLV även när matchresultat saknar godkänd rättning. 29 av 560 tidiga val i 092 hade officiella stängningsodds. Inget av dessa 29 hade ett verifierat utfall.

- [x] Testa hörnor per halvlek i 093. Första halvlek gav −25,43 % på 58 virtuella spel och andra halvlek −3,75 % på 190.

- [x] Återskapa lagens hörnpriser med handikapp och totalodds. Modell 094 gav −17,48 % på 162 virtuella spel.

- [x] Koppla tidigare skott och xG till spelarna i oddslistan. Modell 095 gav +1,90 % på 190 virtuella spel för skott på mål och −12,38 % på 104 för skott. Båda förlorade jämförelsen mot oddsen.
- [x] Kontrollera kvällens 079-priser den 21 december. 12 av 12 tidiga priser fick giltig CLV. Fyra positiva priser på tre spel gav i snitt +4,49 % CLV.

- [x] Återskapa historik för 609 av 693 tidigare skottpriser i ett separat test. Modell 096 gav −13,66 % på skott, −3,82 % på skott på mål och −13,35 % på hörnor. Alla tre föll mot oddsen.
- [x] Visa träningsunderlaget per statistiktyp i träningsrapporten. Modell 079 använde 147 matcher för skott på mål och noll för totala skott vid kontrollen den 21 december kl. 22.58.
- [x] Kontrollera exakt vilka värden modellerna tränat på. Råsvaren styrker 120 av 147 matcher för skott på mål och 120 av 149 för hörnor.

- [x] Kontrollera nattens rättning och omträning. Modell 079 använder nu 18 priser på totala skott från två matcher och 1 119 på skott på mål från 149 matcher. För skott på mål gav åtta positiva priser på fyra spel −30,25 % avkastning över tre matcher.
- [x] Reproducera och lokalt rätta tidsskillnaden på 48,298 sekunder mellan råsvar och rättning. Båda nattmatcherna är fortsatt uteslutna i den strikta datakontrollen.

- [x] Frysa två jämförelser i test 097. Rådatakontrollen godkände 120 matcher för hörnor och 120 för skott på mål. Totala skott inväntar första styrkta matchen. Ordinarie modeller fortsätter parallellt.

- [x] Testa om lagens skottchanser liknar dem motståndaren brukar släppa till. Modell 098 gav +5,04 % på 203 virtuella spel för skott på mål. Intervallet sträckte sig från −9,31 % till +19,54 %. Alla tre marknaderna fick sämre sannolikheter än oddsen.

- [x] Återskapa 4 338 extra historiska priser på 54 matcher. Av dessa fick 2 725 ett senare pris på samma spel mellan fem och femton minuter före avspark. De räknas inte som officiell CLV i V2.
- [x] Provköra det uppdaterade rättningsjobbet på GitHub. Båda jämförelserna i 097 behöll föregående träning när inga nya utfall tillkom.

- [x] Träna på 10 042 äldre prispar och jämföra med 718 senare prispar i V2. Modell 100 gav +4,74 % på 136 virtuella spel för hörnor i andra halvlek, men missade kraven. Stängningsprognosen blev sämre än oförändrat pris på alla fem marknader.

- [x] Räkna om samma 768 hörnval med decembers medianmarginal. För hörnor i andra halvlek behöll 0 av 140 val positivt EV. Detta är ett räkneexempel med senare priser.

- [x] Kontrollera 902 råsvar från Unibet. Samtliga 17 632 granskade heltidsspel på skott och skott på mål hade bara överodds. 4 245 av 4 311 prognospriser kunde kopplas exakt till råsvaret.

- [x] Testa motståndarmålvaktens räddningar och lagets mål som stöd för skott på mål. Modell 103 gav +1,30 % på 236 rättade val men sämre sannolikheter än oddsen. De 17 val som hade stängningsodds saknade godkänd rättning i testunderlaget.

- [x] Testa om Unibet systematiskt missbedömer vissa lags anfall eller försvar. Modell 104 klarade ingen av fem jämförelser på 10 495 rättade prognoser.

- [x] Testa 64 kombinationer av spelstilar i modell 105. Skott på mål slog oddsen och båda jämförelsemodellerna i genomsnittlig prognosprecision. 214 rättade val gav +9,49 %, med ett intervall från −4,23 % till +23,24 %. Inget rättat val hade verifierad CLV. Modellen är underkänd.

- [x] Låsa både spelstil och prisjustering före säsongens första pris i test 106. Skott på mål gav +22,21 % på bara 29 rättade val. På samma priser som i test 105 blev sannolikheterna sämre än oddsen. Ingen marknad klarade kraven.

- [x] Återställa 21 färdigspelade matcher i A-League med 5 542 statistikvärden. Åtta lag hade senast ett resultat för 45–53 dagar sedan. Nu har samtliga 32 lag i de kommande 19 matcherna ett resultat från de senaste fem dagarna. Inga historiska odds återskapades.

- [x] Mäta effekten av att ta bort 40 dagars färsk lagstatistik. I test 108 saknade 102 priser sedan tillräckligt underlag. För 975 andra ändrades prognosen med minst fem procentenheter. Skillnaden i träffsäkerhet var statistiskt osäker.

- [x] Förklara vinsten i test 105. De 178 identiska valen för skott på mål gav +21,55 enheter. Övriga val i modellen gav −1,24. En enda vecka stod för +15,95 av totalt +20,31 enheter.

- [x] Jämföra hemmalag, bortalag och matchens total direkt i modell 110. Skott på mål gav +9,00 % på 218 val men klart sämre sannolikheter än jämförelsemodellen.

- [x] Testa prisändringar för samma spelare och lina. Modell 111 gav −20,41 % på 135 val för skott på mål och −29,78 % på 18 val för skott. Båda är underkända.

- [x] Dela upp modellrapporterna per skottyp och hörnperiod. I modell 079 gäller alla 27 rättade prognoser skott på mål. Åtta virtuella val på tre matcher gav −30,25 %. Sex val hade stängningsodds med i snitt +2,20 % CLV.

- [x] Testa hur mycket lagen varierar och hur lagens siffror samvarierar. Modell 112 gav +11,33 % på 211 virtuella val för skott på mål. Intervallet från −2,82 % till +25,28 % omfattar förlust. Inget rättat val hade verifierat stängningsodds.

- [x] Testa modellerna 105 och 112 på andra matcher från december 2025 till maj 2026. Skott på mål gav −36,62 % respektive −26,93 %. Arkivet saknar exakt publiceringstid för resultaten.

- [x] Kontrollera saknade rättningar i test 112. Samtliga 32 val med stängningsodds saknar verifierat utfall. För skott på mål kan de 30 okända utfallen ändra resultatet till mellan −2,53 % och +22,80 %.

- [x] Verifiera den uppdelade rapporten i drift och testa en ny kontroll mot råstatistiken lokalt. För 20 äldre matcher sparades resultatet och statistiken 30–365 sekunder före den registrerade rättningen. De kan därför inte styrkas enligt tidskravet.

- [x] Jämföra matchtäthet och spelstil i test 115. Ingen marknad klarade båda perioderna.

- [x] Kontrollera när oddsen hämtades i test 115. För skott på mål kom 20,77 av 21,81 vunna enheter vid första registrerade priset. I det äldre arkivet registrerades det normalt cirka 177 timmar före avspark, i det nyare cirka 64 timmar.

- [x] Kontrollera tre uppdaterade matcher mot nya råsvar. Nu går det att styrka 144 hörnprognoser och alla 27 prognoser för skott på mål mot dagens underlag. 810 hörnprognoser på 17 äldre matcher saknar fortsatt en exakt tidskoppling.

## Hur mycket hjälper äldre säsonger?

I [test 120 och 121](ev-model-experiments.md) förbättrade längre historik prognoserna för skott och hörnor över hela matchen jämfört med 120 dagars laghistorik i den senare perioden. Oddsens sannolikheter var ändå bättre på alla fem marknader.

| Marknad | Dec 2025–maj 2026 | Aug–dec 2026 |
|---|---:|---:|
| Skott | −18,75 % på 28 | −7,09 % på 111 |
| Skott på mål | −32,68 % på 72 | +21,17 % på 161 |
| Hörnor hela matchen | −7,14 % på 633 | −16,77 % på 173 |
| Hörnor första halvlek | −10,13 % på 710 | −11,49 % på 65 |
| Hörnor andra halvlek | −13,99 % på 310 | −4,86 % på 197 |

**Skott på mål håller inte över båda perioderna.** Efter periodkontrollen i test 124 återstår 27 orättade val. Om alla förlorade skulle avkastningen i den senare perioden ändå vara +3,77 %. Samtliga 161 rättade val saknade verifierat stängningsodds. De 15 stängningsodds som gick att matcha gällde orättade val. För den äldre perioden används första priser och uppskattade tidpunkter för rättning. I den senare finns fler prisuppdateringar.

I [test 122](ev-model-experiments.md) kom 29,62 av 34,08 virtuella vinstenheter på skott på mål redan vid det första observerade priset. Senare val förklarar alltså bara en mindre del av vinsten. Modellen var sämre än oddsens sannolikheter både vid första priset och vid senare uppdateringar.

I [test 123](ev-model-experiments.md) fick modellen bara träna på det första priset per lag eller matchtotal i V2. Alla senare odds fanns kvar vid besluten. Skott på mål gav då +10,99 % på 189 rättade val. Det 95-procentiga intervallet gick från −4,25 % till +26,18 %. Ingen marknad klarade kraven.

## Prognoser med exakta slutantal

Test 119 kunde använda alla 615 äldre skottpriser som saknade laghistorik och låg mer än 15 minuter före avspark. Av dem hade 483 verifierade utfall. Modellen tränades om dagligen på tidigare resultat. Tabellen visar samtliga rättade virtuella val per marknad.

| Marknad | Val | Avkastning | Val med verifierat stängningsodds |
|---|---:|---:|---:|
| Skott | 2 | +8,00 % | 0 |
| Skott på mål | 28 | +0,71 % | 0 |
| Hörnor hela matchen | 259 | −3,95 % | 1 |
| Hörnor första halvlek | 178 | −8,64 % | 1 |
| Hörnor andra halvlek | 286 | −1,18 % | 2 |

Prognoserna för hörnor i andra halvlek var något träffsäkrare än alla tre jämförelser. Skillnaden var statistiskt osäker. Ingen marknad hade en positiv nedre gräns för avkastningen.

## Kvar i prioriterad ordning

- [ ] **Kontrollera rättningen i drift.** Bekräfta ändringarna på en ny färdigspelad match. Unibets egna rättningar saknas som oberoende jämförelse.
- [ ] **Mer användbar historik.** Koppla fler gamla matcher till tidsstämplade odds, exakt lina och verifierade utfall. Behåll ofullständiga rader som okända. Fyll källuckan 9 november–18 december om uppgifterna finns.
- [ ] **Test 097.** Mät på nya priser om träning med styrkta utfall ger bättre prognoser än både den ordinarie modellen och oddsen.
- [ ] **Totala skott.** Verifiera de första nya prognoserna från 079 och 097 efter omträningen, deras CLV och rättning.
- [ ] **Oberoende prov.** Frys modell och spelregler före nya matcher. Jämför mot marknaden på precis samma priser. Räkna osäkerhet per match.
- [ ] **Godkännande.** Minst 300 rättade positiva EV-observationer på minst 150 matcher, bättre Brier än samtliga jämförelser, positiv genomsnittlig CLV och minst 80 % täckning på tidigare priser. Den nedre 95-procentsgränsen för ROI ska vara positiv, justerat p-värde under 0,05 och datakontrollerna godkända. Därefter krävs en oberoende bekräftelse och manuell granskning.

## Vad underlaget räcker till

**Flersäsongsmodellen 080 stannar i testmiljön.** Jag använde 6 093 äldre matcher för att lära modellen lagstyrka. På 5 008 rättade priser över 261 senare matcher blev Brier-värdet 0,2483 för 080, 0,2562 för V6 och 0,2486 för oddsens sannolikheter. Lägre är bättre. Skillnaden mot oddsen var statistiskt osäker. De 1 799 priser som modellen bedömde som lönsamma motsvarade 896 olika spel på 256 matcher och gav −1,99 % virtuell avkastning.

I det lokala Offline V1-arkivet finns 6 172 unika match-ID:n med lagstatistik från december 2023 till maj 2026. För 1 038 finns minst en primär marknad med matchad statistik, odds före avspark och verifierat utfall. Bara 23 har också en CLV-koppling i det äldre arkivet. En sådan koppling bevisar inte att dagens krav på stängningspris uppfylls.

V6 för bortalagets eller matchens hörnor gav +28,65 % ROI på 156 historiska val över 99 matcher. På 138 senare rättade val över 97 matcher blev det −14,04 %. Två modeller med gradientboosting gav −8,42 % respektive −12,20 % i det historiska testet.

Den nya skottmodellens första tre positiva priser gällde samma spel i samma match. Spelet vann men gav −2,4 % i genomsnittlig CLV på de två tidigare priserna. Bara datakvaliteten klarar granskningen hittills, ett av fem krav.

[Experiment och jämförelser](ev-model-experiments.md) · [Drift och verifiering](v2-backend-verification-status.md) · [Arbetslogg](work-log.md)
