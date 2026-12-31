import type { LeaderboardModel } from '../domain/count-bets';

/** The name on the page, what the model does, and where its bets are. */
export const modelNames: Record<LeaderboardModel['model'], [string, string, string]> = {
  average_218: ['Modell 218', 'Våra egna siffror mot Unibets odds', 'bolag=unibet'],
  count_model_v1: ['Dagens modell', 'Den äldre modellen, mot Unibets odds', 'bolag=unibet&modell=dagens'],
  bet365: ['218 på bet365', 'Samma prognos mot bet365:s odds', 'bolag=bet365'],
  bestPrice: ['Bästa pris', '218 hos det bolag som betalar mest', 'visa=pris'],
  disagreement: ['Oense bolag', 'Unibet och bet365 mot varandra', 'visa=oense'],
  pinnacle: ['Pinnacle som domare', 'Hörnor som Pinnacle värderar högre', 'visa=oense&domare=pinnacle'],
  lineups: ['Med startelvor', '218 när laguttagningen är klar', 'visa=elvor'],
  conditions: ['Väder och tränare', '218 med vind, regn och ny tränare', 'visa=vader'],
  locks: ['Lås om oddset rör sig', 'Vanligt spel som låses om andra sidans odds stiger', 'visa=las'],
  standing: ['Linor som står still', 'bet365 när måloddsen rört sig men inte linan', 'visa=still'],
  goals: ['Mål på bet365', 'Målodds som Pinnacle värderar högre', 'visa=mal'],
  cornerLines: ['Alla hörnlinor', 'Alla bet365:s vanliga hörnlinor mot Pinnacles', 'visa=hornlinor'],
  freshGoals: ['Mål med färska odds', 'Över och under på mål, båda bolagen lästa samtidigt', 'visa=farska-mal'],
  freshCorners: ['Flera hörnspel', 'Upp till tre hörnspel per match hos bet365', 'visa=flera-hornspel'],
  teamCorners: ['Hörnor med lagform', 'Pinnacles hörnor vägda ihop med hur lagen spelar', 'visa=hornor-lagform'],
  cornerHalves: ['Hörnor per halvlek', 'Som Hörnor med lagform, men på varje halvlek', 'visa=hornor-halvlek'],
  adaptive: ['Självjusterande', 'Hörnlinor med en domare som lär sig av varje match', 'visa=sjalvjusterande'],
  asianCorners: ['Asiatiska hörnor', 'bet365:s hörnor som Pinnacle värderar högre', 'visa=asiatiska'],
  tipsterA: ['Tipsterkopian A', 'Skott på bet365, minst 16,7 % värde', 'visa=tipsterkopian&prov=A'],
  tipsterB: ['Tipsterkopian B', 'Skott på bet365, minst 9 % värde', 'visa=tipsterkopian&prov=B'],
  tipsterC: ['Tipsterkopian C', 'Skott på mål på bet365, minst 16,7 % värde', 'visa=tipsterkopian&prov=C'],
  tipsterD: ['Tipsterkopian D', 'Över på skott på mål hos Unibet, minst 16,7 % värde', 'visa=tipsterkopian&prov=D'],
  style: ['Skottland och Portugal', 'Skott på mål i två ligor 218 inte kan', 'visa=ligor'],
  agreement: ['Två håller med', 'Vår prognos och bolagen säger samma sak', 'visa=ense'],
};
