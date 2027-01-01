import { useState, type ReactNode } from 'react';
import { Choice } from '../../components/Choice';
import { modelNames } from '../../components/model-names';
import { Peek } from '../../components/Peek';
import { StateNotice } from '../../components/StateNotice';
import { useMatchPrices } from '../../data/queries';
import { bestBets, BOOKS, chanceOf, nearest, offered, payingMost, SIDES, type BacktestPart, type Book, type Offered } from '../../domain/backtest';
import { count, groupBy, odds, percent, when } from '../../domain/count-bets';
import { earlierGroups, moves, type PriceSide } from '../../domain/prices';
import type { MatchDetailResponse } from '../../domain/types';
import { HitHistory } from './HitHistory';

const STATS: Record<string, string> = { totalShots: 'Skott', shotsOnGoal: 'Skott på mål', cornerKicks: 'Hörnor', yellowCards: 'Kort', offsides: 'Offside', fouls: 'Frisparkar' };
const PERIODS: Record<string, string> = { ALL: 'Hela matchen', '1ST': 'Första halvlek', '2ND': 'Andra halvlek' };
const SCOPES = ['total', 'home', 'away'];
const SHOWN = 6;
const BEST = 5;
type Latest = 'all' | '10' | '5';

/** The name of the model that counted, and what there is to know before its value is trusted. */
const MODELS: Record<string, { name: string; note?: (part: BacktestPart) => string | null }> = {
  shots_blend_v1: { name: modelNames.teamShots[0] },
  targets_blend_v1: { name: modelNames.teamTargets[0], note: () => 'bet365:s odds har rört sig mot modellens siffra, men den är inte bevisad med resultat än.' },
  corners_blend_v1: { name: modelNames.teamCorners[0] },
  average_218: { name: modelNames.average_218[0], note: (part) => (part.statKey === 'cornerKicks' ? 'Vår hörnmodell saknar odds från Pinnacle här. Modell 218 räknar i stället, och den spelar inte hörnor.'
    : part.lines.some((line) => line.bet365) ? 'Modellen är inte bevisad mot bet365 och följer knappt med när oddsen ändras. Lita mindre på höga EV här.' : null) },
  corner_halves_v1: { name: modelNames.cornerHalves[0] },
  shot_halves_v1: { name: 'Skott per halvlek', note: () => 'Modellen gissar antalet i halvleken bra, men den är inte testad mot bolagens odds än. Lita mindre på EV här.' },
};

const place = (list: string[], value: string) => (list.includes(value) ? list.indexOf(value) : list.length);
const lineOf = (line: number) => line.toLocaleString('sv-SE');
const nameOf = (statKey: string) => STATS[statKey] ?? statKey;
const tone = (ev: number | null) => (ev === null ? '' : ev > 0 ? ' is-plus' : ' is-minus');

/** Reads as plain text with an arrow. Stays plain text when there is nothing to choose between. */
function Picker({ label, value, options, onChange }: { label: string; value: string; options: [string, string][]; onChange: (value: string) => void }) {
  if (options.length < 2) return <span className="builder-pick">{options[0]?.[1]}</span>;
  return (
    <select className="builder-pick" aria-label={label} value={value} onChange={(event) => onChange(event.target.value)}>
      {options.map(([key, text]) => <option value={key} key={key}>{text}</option>)}
    </select>
  );
}

export function BetBuilder({ data, homeName, awayName }: { data: MatchDetailResponse; homeName: string; awayName: string }) {
  const [latest, setLatest] = useState<Latest>('all');
  const [picks, setPicks] = useState<Record<string, { scope: string; period: string }>>({});
  const [wide, setWide] = useState<string[]>([]);
  const [started] = useState(() => Date.parse(data.match.startTime ?? '') <= Date.now());
  const prices = useMatchPrices(data.match.matchKey).data;
  const touch = window.matchMedia?.('(hover: none)').matches ?? false;
  const parts = [...data.backtest?.parts ?? []].sort((a, b) => place(Object.keys(STATS), a.statKey) - place(Object.keys(STATS), b.statKey)
    || place(Object.keys(PERIODS), a.period) - place(Object.keys(PERIODS), b.period) || place(SCOPES, a.scope) - place(SCOPES, b.scope));
  if (!parts.length) return <section className="analytics-panel analytics-panel--padded"><StateNotice state="empty" title="Inga odds än" detail="Varken bet365 eller Unibet har släppt odds på den här matchen, eller så har vi inte hämtat dem än." /></section>;

  const names = { home: homeName, away: awayName };
  const target = (scope: string) => (scope === 'home' ? homeName : scope === 'away' ? awayName : 'Båda lagen');
  const title = ({ part, line, side }: Offered) => `${SIDES[side]} ${lineOf(line.line)} ${nameOf(part.statKey).toLowerCase()}`;
  const where = (part: BacktestPart) => `${target(part.scope)}${part.period === 'ALL' ? '' : `, ${(PERIODS[part.period] ?? part.period).toLowerCase()}`}`;
  const best = bestBets(parts);
  const unibetAt = data.marketOffers.map((offer) => offer.updatedAt ?? '').sort().at(-1);

  // The exact line at Unibet, or the match when that line has no address of its own. bet365 has no such addresses.
  const address = ({ line, side, book }: Offered) => (started || book !== 'unibet' ? null
    : prices?.lines[line.unibet?.offerKey ?? '']?.links[side] ?? (line.unibet?.eventId ? `https://www.unibet.se/betting/sports/event/${line.unibet.eventId}` : null));

  const panel = (bet: Offered) => {
    const { part, line, side } = bet;
    const chance = chanceOf(line, side);
    const path = bet.book === 'unibet' ? moves(prices?.lines[line.unibet?.offerKey ?? '']?.history, side) : [];
    const href = address(bet);
    const facts: [string, string | null][] = [
      [`EV hos ${BOOKS[bet.book]}`, bet.ev === null ? null : percent(bet.ev)],
      ['Vår chans', chance === null ? null : `${Math.round(chance * 100)} %`],
      ['Odds utan EV', chance === null ? null : odds(1 / chance)],
      ['Vi väntar oss', part.expected === null ? null : count(part.expected)],
      ['Oddset har gått', path.length > 1 ? `${odds(path[0]!.odds)} → ${odds(path[path.length - 1]!.odds)}` : null],
    ];
    return (
      <>
        <h3>{title(bet)} · {where(part)}</h3>
        {prices ? <HitHistory groups={earlierGroups(prices.earlier, part.statKey, part.period, part.scope, latest === 'all' ? Infinity : Number(latest))} line={line.line} side={side} names={names} /> : <p className="peek__note">Hämtar tidigare matcher…</p>}
        {part.statKey === 'yellowCards' && <p className="peek__note">Här räknas bara gula kort. Bolagen räknar även röda.</p>}
        <dl className="peek__facts">{facts.map(([label, value]) => value && <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
        {touch && href && <a className="peek__link" href={href} target="_blank" rel="noopener noreferrer">Öppna hos Unibet</a>}
      </>
    );
  };

  /** Pointing at odds shows the earlier matches. So does a tap. A click with a mouse goes to the line at Unibet. */
  const price = (bet: Offered, className: string, children: ReactNode) => {
    const href = touch ? null : address(bet);
    const label = `${title(bet)}, ${where(bet.part)}, ${BOOKS[bet.book]}, odds ${odds(bet.odds)}, ${bet.ev === null ? 'EV saknas' : `EV ${percent(bet.ev)}`}`;
    return (
      <Peek label={`Tidigare matcher: ${title(bet)}`} content={panel(bet)}>
        {({ open, ...trigger }) => (href
          ? <a className={className} href={href} target="_blank" rel="noopener noreferrer" aria-label={`${label}. Öppna hos Unibet`} {...trigger}>{children}</a>
          : <button type="button" className={className} aria-label={label} {...trigger} onClick={(event) => open(event.currentTarget)}>{children}</button>)}
      </Peek>
    );
  };

  return (
    <div className="builder">
      <section className="analytics-panel builder-top" aria-label="Bästa spelen">
        <header><h2>Bästa spelen</h2><p>Högst EV först, ett spel per marknad hos det bolag som betalar mest. EV är modellens uträkning, inte en bevisad vinst.</p></header>
        {best.length ? (
          <ol>
            {(wide.includes('best') ? best : best.slice(0, BEST)).map((bet, index) => (
              <li key={`${bet.part.statKey}${bet.part.period}${bet.part.scope}`}>
                {price(bet, 'builder-best', (
                  <>
                    <i>{index + 1}</i>
                    <span><strong>{title(bet)}</strong><small>{where(bet.part)} · {BOOKS[bet.book]}</small></span>
                    <b>{odds(bet.odds)}</b><em>{percent(bet.ev)}</em>
                  </>
                ))}
              </li>
            ))}
          </ol>
        ) : <p className="builder-empty">Modellerna hittar inget spel med oddsen just nu.</p>}
        {best.length > BEST && <button type="button" className="builder-more" onClick={() => setWide(wide.includes('best') ? wide.filter((key) => key !== 'best') : [...wide, 'best'])}>{wide.includes('best') ? 'Visa färre' : `Visa alla ${best.length}`}</button>}
      </section>

      <div className="builder-latest"><span aria-hidden="true">Räkna träffar på</span><Choice<Latest> label="Räkna träffar på" value={latest} onChange={setLatest} options={[['all', 'Alla matcher'], ['10', '10 senaste'], ['5', '5 senaste']]} /></div>

      {groupBy(parts, (part) => part.statKey).map(([statKey, all]) => {
        const periods = groupBy(all, (part) => part.period).map(([key]) => key);
        const period = periods.find((key) => key === picks[statKey]?.period) ?? periods[0]!;
        const scopes = all.filter((part) => part.period === period).map((part) => part.scope);
        const scope = scopes.find((key) => key === picks[statKey]?.scope) ?? scopes[0]!;
        const part = all.find((row) => row.period === period && row.scope === scope)!;
        const model = MODELS[part.model ?? ''];
        const note = part.model === null ? 'Vi har ingen modell som slagit oddsen här, så vi visar inget EV.' : model?.note?.(part);
        const open = wide.includes(statKey);
        const lines = open ? part.lines : nearest(part.lines, SHOWN);
        // A bookmaker only gets a column where it sells the side at all.
        const columns = (['over', 'under'] as const).map((side): [PriceSide, Book[]] => [side, (['bet365', 'unibet'] as const).filter((book) => part.lines.some((line) => line[book]?.[side]))]).filter(([, books]) => books.length);
        const actual = data.actualStats?.find((row) => row.statKey === statKey && row.period === period && (row.scope === 'all' ? 'total' : row.scope) === scope)?.actualValue ?? null;
        const read = [part.bet365At && `bet365 ${when(part.bet365At)}`, unibetAt && part.lines.some((line) => line.unibet) && `Unibet ${when(unibetAt)}`].filter(Boolean);
        const pick = (change: Partial<{ scope: string; period: string }>) => setPicks({ ...picks, [statKey]: { scope, period, ...change } });
        return (
          <details className="analytics-panel builder-group" open key={statKey}>
            <summary><h2>{nameOf(statKey)}</h2></summary>
            <div className="builder-picks">
              <Picker label={`Lag för ${nameOf(statKey).toLowerCase()}`} value={scope} options={scopes.map((key) => [key, target(key)])} onChange={(value) => pick({ scope: value })} />
              <Picker label={`Period för ${nameOf(statKey).toLowerCase()}`} value={period} options={periods.map((key) => [key, PERIODS[key] ?? key])} onChange={(value) => pick({ period: value })} />
            </div>
            {(model || actual !== null) && <p className="builder-model">{model && <span>Modell: <strong>{model.name}</strong>{part.expected !== null && ` · väntar ${count(part.expected)}`}</span>}{actual !== null && <strong>Blev {actual}{statKey === 'yellowCards' && ' gula'}</strong>}</p>}
            {note && <p className="builder-note">{note}</p>}
            <table className="builder-lines" aria-label={`${nameOf(statKey)}, ${PERIODS[period] ?? period}, ${target(scope)}`}>
              <thead>
                <tr><th scope="col" rowSpan={2}>Lina</th>{columns.map(([side, books]) => <th scope="colgroup" colSpan={books.length} key={side}>{SIDES[side]}</th>)}</tr>
                <tr>{columns.flatMap(([side, books]) => books.map((book, i) => <th scope="col" key={side + book} className={i ? undefined : 'is-first'}>{BOOKS[book]}</th>))}</tr>
              </thead>
              <tbody>{lines.map((line) => (
                <tr key={line.line}>
                  <th scope="row">{lineOf(line.line)}</th>
                  {columns.flatMap(([side, books]) => books.map((book, i) => {
                    const bet = offered(part, line, side, book);
                    return (
                      <td key={side + book} className={i ? undefined : 'is-first'}>{bet
                        ? price(bet, `builder-cell${tone(bet.ev)}${payingMost(line, side) === book ? ' is-best' : ''}`, <><strong>{odds(bet.odds)}</strong>{bet.ev !== null && <span>{percent(bet.ev)}</span>}</>)
                        : <span className="builder-cell builder-cell--none">–</span>}</td>
                    );
                  }))}
                </tr>
              ))}</tbody>
            </table>
            {part.lines.length > SHOWN && <button type="button" className="builder-more" aria-expanded={open} onClick={() => setWide(open ? wide.filter((key) => key !== statKey) : [...wide, statKey])}>{open ? 'Visa färre' : `Visa alla ${part.lines.length} linor`}</button>}
            {read.length > 0 && <p className="builder-read">Oddsen lästes: {read.join(' · ')}</p>}
          </details>
        );
      })}
    </div>
  );
}
