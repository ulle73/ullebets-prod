import type { LeaderboardModel } from '../domain/count-bets';
import { modelNames } from './model-names';

/** One thing the bets page can show: a model, or an overview of several. `search` is what the address says about it. */
export interface BetView { key: string; name: string; about: string; search: string }

const model = (key: LeaderboardModel['model'], about?: string): BetView => {
  const [name, text, search] = modelNames[key];
  const own = new URLSearchParams(search);
  own.delete('bolag'); // The bookmaker is a filter of its own.
  return { key, name, about: about ?? text, search: own.toString() };
};

export const betViews: [string, BetView[]][] = [
  ['Börja här', [{ key: 'daily', name: 'Dagens spel', about: 'En lista med de bästa spelen från alla matcher', search: 'visa=dagens' }]],
  ['Våra prognoser', [
    model('average_218', 'Våra egna siffror mot Unibets och bet365:s odds'), model('bestPrice'), model('lineups'), model('conditions'), model('style'), model('count_model_v1'), model('teamShots'), model('teamTargets'),
    { key: 'tipster', name: 'Tipsterkopian', about: 'Räknar skott ungefär som en tipster gör', search: 'visa=tipsterkopian' },
  ]],
  ['Bolagen mot varandra', [model('disagreement'), model('agreement'), model('standing'), model('locks')]],
  ['Mål och hörnor mot Pinnacle', [model('goals'), model('freshGoals'), model('pinnacle'), model('asianCorners'), model('cornerLines'), model('freshCorners'), model('teamCorners'), model('cornerHalves'), model('adaptive')]],
  ['Översikter', [
    { key: 'board', name: 'Alla modeller', about: 'Topplistan: jämför och sortera', search: 'visa=topplista' },
    { key: 'compare', name: 'Jämför odds', about: 'Vilket bolag betalar mest?', search: 'visa=jamfor' },
    { key: 'plus', name: 'Alla plus\u2011spel', about: 'Varje lina som 218 tycker är plus', search: 'visa=plus' },
    { key: 'closing', name: 'Mot stängningsoddset', about: 'Odds som CLV-modellen tror sjunker', search: 'visa=stangning' },
  ]],
];

const all = betViews.flatMap(([, views]) => views);
const first = all.find((view) => view.key === 'average_218')!;
const parts = ['visa', 'modell', 'domare'] as const;

/** Upcoming and graded are two sides of the same model, and the bets at bet365 are always those of 218. */
export function viewOf(params: URLSearchParams): BetView {
  const now = {
    visa: params.get('visa') === 'rattade' ? null : params.get('visa'),
    modell: params.get('bolag') === 'bet365' ? null : params.get('modell'),
    domare: params.get('domare'),
  };
  const fits = (view: BetView, keys: readonly (typeof parts)[number][]) => keys.every((key) => new URLSearchParams(view.search).get(key) === now[key]);
  return all.find((view) => fits(view, parts)) ?? all.find((view) => fits(view, ['visa'])) ?? first;
}

/** The address of another view. Graded stays graded, and the filters follow along where they mean something. */
export function searchFor(view: BetView, params: URLSearchParams): URLSearchParams {
  const next = new URLSearchParams(params);
  const settled = params.get('visa') === 'rattade' || params.get('klart') === 'ja';
  for (const key of [...parts, 'klart', 'odds', 'prov', 'sortera', 'ordning']) next.delete(key);
  new URLSearchParams(view.search).forEach((value, key) => next.set(key, value));
  if (view.key === 'count_model_v1') next.delete('bolag');
  // The page of 218 names a bookmaker by itself, and the table of all models starts with both. Only that table has goals as a choice.
  if (view.key === 'board') next.delete('bolag');
  else if (next.get('typ') === 'goals') next.delete('typ');
  if (settled && !next.has('visa')) next.set('visa', 'rattade');
  else if (settled && !['board', 'compare', 'closing'].includes(view.key)) next.set('klart', 'ja');
  return next;
}
