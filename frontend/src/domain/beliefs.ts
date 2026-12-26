/**
 * Common beliefs in football betting against our own matches. Measured 2026-12-26 with scripts/offline_v2/measure_beliefs.py on
 * 1,486 played matches in seven leagues. Those marked with another script come from tests logged in docs/work-log.md.
 * "Ja" and "Nej" only where the 95 % interval leaves out no effect. "Nej" on cards when trailing: it leaves out 10 % more. Run the scripts again to refresh the numbers.
 */
export type Verdict = 'yes' | 'partly' | 'no';
export interface Belief { claim: string; verdict: Verdict; figure: string; measure: string; text: string; basis: string; link?: { to: string; label: string }; }

export const VERDICTS: Record<Verdict, string> = { yes: 'Stämmer', partly: 'Delvis', no: 'Stämmer inte' };

export const BELIEFS: Belief[] = [
  { claim: 'Lag i underläge skjuter mer', verdict: 'yes', figure: '+14\u00a0%', measure: 'skott i underläge', text: 'Lag i underläge skjuter 14\u00a0% mer än de brukar vid samma tid i matchen. Lag i ledning skjuter 20\u00a0% mindre.', basis: 'Matcher utan rött kort' },
  // scripts/offline_v2/measure_state_quality.py
  { claim: 'Ett skott i underläge är lika farligt som andra skott', verdict: 'no', figure: '−10\u00a0%', measure: 'xG per skott i underläge', text: 'Lag i underläge skjuter mer men sämre. Allt som allt ger det bara omkring 4\u00a0% mer xG, och det kan vara slump. I ledning är det tvärtom: färre skott, men vart och ett är värt 14\u00a0% mer.', basis: '1\u00a0138 matcher utan rött kort, straffar ej med' },
  { claim: 'Första målet avgör', verdict: 'yes', figure: '70\u00a0%', measure: 'vinner', text: 'Laget som gör första målet vinner 70\u00a0% av matcherna, spelar oavgjort i 18\u00a0% och förlorar 12\u00a0%.', basis: '1\u00a0390 matcher med mål' },
  { claim: 'Målen kommer sent', verdict: 'yes', figure: '24\u00a0%', measure: 'av målen från minut 76', text: 'Sista kvarten har flest mål, 24\u00a0%. Vore de jämnt fördelade skulle den ha 17\u00a0%. Tilläggstiden är med, så kvarten är också längre än de andra.', basis: '4\u00a0273 mål' },
  { claim: 'Bortalag får fler gula kort', verdict: 'yes', figure: '2,12', measure: 'mot 1,94 hemma', text: 'Skillnaden finns men är liten: ett extra kort på ungefär sex matcher.', basis: '1\u00a0486 matcher' },
  // scripts/offline_v2/measure_card_state.py
  { claim: 'Korten kommer sent', verdict: 'yes', figure: '34\u00a0%', measure: 'av korten från minut 76', text: 'Sista kvarten har dubbelt så många gula kort som om de vore jämnt fördelade. Första halvtimmen har bara 14\u00a0%. Tilläggstiden är med.', basis: '1\u00a0206 matcher utan rött kort', link: { to: '/statistik?visa=ledningar&fraga=kvar', label: 'Se hur mycket som är kvar' } },
  { claim: 'Lag i underläge får fler gula kort', verdict: 'no', figure: '−2\u00a0%', measure: 'gula kort i underläge', text: 'Lag i underläge får ungefär lika många kort som de brukar vid samma tid i matchen. Skillnaden är så liten att den kan vara slump, och tio procent fler kan vi utesluta.', basis: '1\u00a0206 matcher utan rött kort' },
  // scripts/offline_v2/measure_added_time.py
  { claim: 'Jämna matcher får längre tilläggstid', verdict: 'yes', figure: '+0,7\u00a0min', measure: 'efter 90 minuter', text: 'Skiljer det högst ett mål lägger domaren till mer än när matchen är avgjord med två mål eller fler. Om det är hemmalaget eller bortalaget som jagar gör ingen säker skillnad.', basis: '1\u00a0407 matcher', link: { to: '/statistik?visa=ligor', label: 'Se tilläggstiden per liga' } },
  { claim: 'En straff är så gott som mål', verdict: 'partly', figure: '77\u00a0%', measure: 'av straffarna blir mål', text: 'Nästan var fjärde straff missas. Det blir straff i 23\u00a0% av matcherna. Vi kunde inte visa att lag som har fått många straffar får fler framöver.', basis: '413 straffar i 1\u00a0487 matcher' },
  // scripts/offline_v2/test_set_takers.py
  { claim: 'Den som slog förra straffen slår nästa', verdict: 'partly', figure: '46\u00a0%', measure: 'av straffarna', text: 'Mer än varannan straff slogs av någon annan, trots att den förra skytten hade spelat nyligen. Därför visar vi vilka som har slagit, men ingen chans för nästa. Frisparkar mot mål går ungefär lika ofta, 48\u00a0%, till den som har skjutit flest av lagets senaste tio.', basis: '150 straffar sedan 15 september' },
  // scripts/offline_v2/measure_added_time.py
  { claim: 'Avbytare skjuter mer än de som startat', verdict: 'yes', figure: '+27\u00a0%', measure: 'skott per spelare på planen', text: 'Avbytare skjuter 27\u00a0% mer än sin andel av spelarna på planen, och gör lika mycket fler mål. En förklaring kan vara att det ofta är anfallare som byts in. De gör 16\u00a0% av alla mål utom straffar.', basis: '1\u00a0206 matcher utan rött kort' },
  { claim: 'Laget som skjuter mest vinner', verdict: 'partly', figure: '47\u00a0%', measure: 'vinner', text: 'Laget med flest skott vinner 47\u00a0% och förlorar 30\u00a0%. Skott på mål säger mer: där vinner laget med flest 61\u00a0% och förlorar 18\u00a0%.', basis: '1\u00a0438 och 1\u00a0328 matcher' },
  { claim: '2–0 är den farligaste ledningen', verdict: 'no', figure: '92\u00a0%', measure: 'vinner', text: 'Lag som har lett med 2–0 vinner 92\u00a0% och förlorar bara 2\u00a0%. Lag som har lett med ett mål vinner 71\u00a0%.', basis: '618 ledningar med 2–0' },
  { claim: 'Man är som sårbarast när man just har gjort mål', verdict: 'no', figure: '−32\u00a0%', measure: 'mål för motståndaren', text: 'Motståndaren gör färre mål än normalt de närmaste fem minuterna, 167 mot väntade 246. En del av det beror på att spelet står still efter ett mål.', basis: '1\u00a0335 matcher med mål' },
  { claim: 'Det blir färre skott efter ett rött kort', verdict: 'no', figure: '+46\u00a0%', measure: 'skott med en man mer', text: 'Laget med tio man skjuter 42\u00a0% mindre än det brukar, men motståndaren skjuter 46\u00a0% mer. Matchens antal skott blir ungefär detsamma.', basis: '136 matcher, rött kort i minut 15–75' },
  { claim: 'Laget med flest hörnor vinner oftast', verdict: 'no', figure: '40\u00a0%', measure: 'vinner', text: 'Laget med flest hörnor vinner 40\u00a0% och förlorar 37\u00a0%. Så liten skillnad kan vara slump.', basis: '1\u00a0347 matcher' },
  // scripts/offline_v2/test_team_lines.py
  { claim: 'Gick det över förra gångerna går det över igen', verdict: 'no', figure: '1 av 5', measure: 'sorters spel höll', text: 'Hur ofta ett lag gått över Unibets lina sa inget säkert om nästa match för hörnor, skott, skott på mål eller gula kort. Bara för offside höll det, men där är Unibets odds så låga att alla spel på över tillsammans gick kraftigt back.', basis: '623 matcher med odds' },
  // scripts/offline_v2/test_goal_shares.py
  { claim: 'Har båda lagen ofta gjort mål blir det så igen', verdict: 'no', figure: '61\u00a0%', measure: 'när det borde bli 69\u00a0%', text: 'När lagens tidigare matcher talade för 69\u00a0% slutade 61\u00a0% med mål åt båda håll. När de talade för bara 48\u00a0% blev det 57\u00a0%. Ligans snitt gissade minst lika bra. Detsamma gällde över 1,5 mål, och för över 2,5, över 3,5 och hållen nolla var lagens egna siffror inte säkert bättre.', basis: '969 matcher' },
  // scripts/offline_v2/test_goal_luck.py
  { claim: 'Lag som gör fler mål än chanserna fortsätter med det', verdict: 'no', figure: '−0,13', measure: 'mål mot chanserna i nästa match', text: 'De lag som låg högst hade gjort 0,43 mål mer per match än chanserna var värda. I nästa match låg de strax under. Överskottet försvann.', basis: '1\u00a0232 lagmatcher', link: { to: '/statistik?visa=tur', label: 'Se lagen just nu' } },
];
