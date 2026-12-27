import { useState, type ReactNode } from 'react';
import { Choice as Buttons } from '../../components/Choice';
import { OddsMoves } from '../../components/OddsMoves';
import { Peek } from '../../components/Peek';
import { StateNotice } from '../../components/StateNotice';
import { useMatchPrices } from '../../data/queries';
import { count, groupBy, modelOptions, percent, when, type CountModel } from '../../domain/count-bets';
import { formatOdds } from '../../domain/formatters';
import { earlierCounts, wentOver, type PriceSide } from '../../domain/prices';
import type { MarketOffer, MatchDetailResponse } from '../../domain/types';
import { HitHistory } from './HitHistory';

type Choice = { offer: MarketOffer; side: PriceSide };

const NAMES: Record<string, string> = {
  cornerKicks: 'Hörnor', totalShots: 'Skott', totalShotsOnGoal: 'Skott', shotsOnGoal: 'Skott på mål', yellowCards: 'Kort', offsides: 'Offside', fouls: 'Frisparkar',
};
const PERIODS: Record<string, string> = { ALL: 'Hela matchen', '1ST': 'Första halvlek', '2ND': 'Andra halvlek' };
// Same order as the odds sites: home team, the whole match, away team.
const SCOPES = ['home', 'total', 'all', 'away'];
const SHOWN = 10;

const place = (list: string[], value: string | null) => (value !== null && list.includes(value) ? list.indexOf(value) : list.length);
const oddsOf = ({ offer, side }: Choice) => (side === 'over' ? offer.overOdds : offer.underOdds);
/** The offer as the chosen model prices it. Lines 218 has no forecast for keep the old formula, which is marked as such. */
const pricedBy = (offer: MarketOffer, model: CountModel): MarketOffer => {
  if (model === 'count_model_v1') return offer;
  if (offer.average) return { ...offer, ...offer.average, valueModel: 'count' };
  if (offer.valueModel !== 'count') return offer;
  const rest = { ...offer };
  delete rest.valueModel;
  return { ...rest, expected: null, overProbability: null, underProbability: null, overEv: null, underEv: null };
};
/** 218 was tested with this rule only: over on shots, odds from 1.5 to 4. */
const playable = ({ offer, side }: Choice, model: CountModel) => model === 'count_model_v1'
  || (side === 'over' && offer.period === 'ALL' && (offer.statKey === 'totalShots' || offer.statKey === 'shotsOnGoal') && offer.overOdds !== null && offer.overOdds >= 1.5 && offer.overOdds <= 4);

/** The old formula sometimes only turns Unibet's odds around: the value is then nothing but rounding, and no view of ours. */
const echoes = (offer: MarketOffer) => offer.valueModel === 'formula' && [offer.overEv, offer.underEv].every((ev) => Math.abs(ev ?? 0) < 1e-9);
const evOf = ({ offer, side }: Choice) => (echoes(offer) ? null : (side === 'over' ? offer.overEv : offer.underEv) ?? null);
const chanceOf = ({ offer, side }: Choice) => (echoes(offer) ? null : (side === 'over' ? offer.overProbability : offer.underProbability) ?? null);
const keyOf = ({ offer, side }: Choice) => `${offer.offerKey}:${side}`;
const lineOf = (offer: MarketOffer) => offer.line?.toLocaleString('sv-SE') ?? '—';
const nameOf = (stat: string | null) => NAMES[stat ?? ''] ?? stat ?? 'Okänt';
const tone = (ev: number | null) => (ev === null ? '' : ev > 0 ? ' is-plus' : ' is-minus');

const scopeOf = (offer: MarketOffer) => (offer.scope === 'all' ? 'total' : offer.scope ?? '');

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
  const [chosen, setModel] = useState<CountModel | null>(null);
  const counted = data.marketOffers.filter((offer) => offer.valueModel === 'count');
  // 218 is the standard. Matches it has never priced open on today's model, so their values stay visible.
  const missing = counted.length > 0 && !counted.some((offer) => offer.average);
  const model = chosen ?? (missing ? 'count_model_v1' : 'average_218');
  const onlyToday = new Set(model === 'average_218' ? counted.filter((offer) => !offer.average).map((offer) => offer.offerKey) : []);
  const [showAll, setShowAll] = useState(false);
  const [picks, setPicks] = useState<Record<string, { scope: string; period: string }>>({});
  const matchKey = data.match.matchKey;
  const prices = useMatchPrices(matchKey).data;
  const [started] = useState(() => Date.parse(data.match.startTime ?? '') <= Date.now());
  const touch = window.matchMedia?.('(hover: none)').matches ?? false;
  const offers = data.marketOffers.map((offer) => pricedBy(offer, model)).sort((a, b) => place(Object.keys(NAMES), a.statKey) - place(Object.keys(NAMES), b.statKey)
    || place(Object.keys(PERIODS), a.period) - place(Object.keys(PERIODS), b.period) || place(SCOPES, a.scope) - place(SCOPES, b.scope) || (a.line ?? 0) - (b.line ?? 0));
  if (!offers.length) return <section className="analytics-panel analytics-panel--padded"><StateNotice state="empty" title="Inga odds än" detail="Unibet har inte släppt odds på den här matchen, eller så har vi inte hämtat dem än." /></section>;

  const target = (scope: string | null) => (scope === 'home' ? homeName : scope === 'away' ? awayName : 'Båda lagen');
  const title = ({ offer, side }: Choice) => `${side === 'over' ? 'Över' : 'Under'} ${lineOf(offer)} ${nameOf(offer.statKey).toLowerCase()}`;
  const plus = offers.filter((offer) => offer.valueModel === 'count')
    .flatMap((offer): Choice[] => [{ offer, side: 'over' }, { offer, side: 'under' }])
    .filter((row) => (evOf(row) ?? 0) > 0 && playable(row, model)).sort((a, b) => (evOf(b) ?? 0) - (evOf(a) ?? 0));
  const updated = offers.map((offer) => offer.updatedAt ?? '').sort().at(-1);

  // The exact line at Unibet, or the match when that line has no address of its own.
  const unibet = ({ offer, side }: Choice) => (started ? null : prices?.lines[offer.offerKey ?? '']?.links[side] ?? (offer.eventId ? `https://www.unibet.se/betting/sports/event/${offer.eventId}` : null));
  const earlier = (offer: MarketOffer) => earlierCounts(prices?.earlier, offer.statKey ?? '', offer.period ?? '', scopeOf(offer));
  const names = { home: homeName, away: awayName };

  const facts = (row: Choice) => {
    const chance = chanceOf(row);
    const rows: [string, string | null][] = [
      ['Vår EV', evOf(row) === null ? null : percent(evOf(row))],
      ['Vår chans', chance === null ? null : `${Math.round(chance * 100)} %`],
      ['Odds utan EV', chance ? formatOdds(1 / chance) : null],
      ['Vi väntar oss', typeof row.offer.expected === 'number' ? count(row.offer.expected) : null],
    ];
    return (
      <>
        <h3>{title(row)} · {target(row.offer.scope)}</h3>
        <OddsMoves matchKey={matchKey} offerKey={row.offer.offerKey ?? ''} side={row.side} />
        <dl className="peek__facts">{rows.map(([label, value]) => value && <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
      </>
    );
  };

  /** Click goes to Unibet, pointing at it shows how the odds have moved. */
  const priceLink = (row: Choice, className: string, children: ReactNode, name?: string) => (
    <Peek label={`Så har oddset rört sig: ${title(row)}`} content={facts(row)}>
      {({ open, ...trigger }) => {
        const href = unibet(row);
        return href
          ? <a className={className} href={href} target="_blank" rel="noopener noreferrer" aria-label={name && `${name}. Öppna hos Unibet`} {...trigger}>{children}</a>
          : <button type="button" className={className} aria-label={name} {...trigger} onClick={(event) => open(event.currentTarget)}>{children}</button>;
      }}
    </Peek>
  );

  const cell = (offer: MarketOffer, side: PriceSide) => {
    const row = { offer, side };
    const price = oddsOf(row);
    const ev = evOf(row);
    if (price === null) return <td><span className="builder-cell builder-cell--none">—</span></td>;
    return (
      <td>{priceLink(row, `builder-cell${offer.valueModel === 'count' ? tone(ev) : ' is-old'}`, <><strong>{formatOdds(price)}</strong><span>{ev === null ? 'EV saknas' : percent(ev)}</span></>,
        `${title(row)}, ${target(offer.scope)}, odds ${formatOdds(price)}, ${ev === null ? 'EV saknas' : `EV ${percent(ev)}`}`)}</td>
    );
  };

  /** How often the line has been beaten in both teams' earlier matches. */
  const hits = (offer: MarketOffer) => {
    const rows = earlier(offer);
    const line = offer.line;
    if (!rows.length || line === null) return <span className="builder-hits builder-hits--none">{prices ? '—' : '…'}</span>;
    const over = wentOver(rows, line);
    const row: Choice = { offer, side: 'over' };
    return (
      <Peek label={`Tidigare matcher: ${title(row)}`} content={(
        <>
          <h3>{title(row)} · {target(offer.scope)}</h3>
          <HitHistory rows={rows} line={line} names={names} {...(offer.statKey === 'yellowCards' ? { note: 'Här räknas bara gula kort. Unibet räknar även röda.' } : {})} />
          {touch && offer.overOdds !== null && <OddsMoves matchKey={matchKey} offerKey={offer.offerKey ?? ''} side="over" />}
        </>
      )}>
        {({ open, ...trigger }) => (
          <button type="button" className="builder-hits" aria-label={`Gick över ${lineOf(offer)} i ${over} av ${rows.length} matcher. Visa matcherna`} {...trigger} onClick={(event) => open(event.currentTarget)}>{over}/{rows.length}</button>
        )}
      </Peek>
    );
  };

  return (
    <div className="builder">
      <section className="analytics-panel builder-top" aria-label="Bästa spelen">
        <Buttons<CountModel> label="Modell" value={model} onChange={setModel} options={modelOptions} />
        {missing && <p className="builder-note">Modell 218 har inte räknat på den här matchen.{model === 'count_model_v1' && ' Därför visas dagens modell.'}</p>}
        <header><h2>Bästa spelen</h2><p>Högst EV först. Oddsen är hämtade {updated ? when(updated) : 'vid okänd tid'}. EV är modellens uträkning, inte en bevisad vinst.{model === 'average_218' && ' Modell 218 spelar bara över på skott och skott på mål, till odds 1,50–4.'}</p></header>
        {plus.length ? (
          <ol>
            {(showAll ? plus : plus.slice(0, SHOWN)).map((row, index) => (
              <li key={keyOf(row)}>
                {priceLink(row, 'builder-best', (
                  <>
                    <i>{index + 1}</i>
                    <span><strong>{title(row)}</strong><small>{target(row.offer.scope)} · {(PERIODS[row.offer.period ?? ''] ?? '').toLowerCase()}</small></span>
                    <b>{formatOdds(oddsOf(row))}</b><em>{percent(evOf(row))}</em>
                  </>
                ))}
              </li>
            ))}
          </ol>
        ) : <p className="builder-empty">{model === 'average_218' && counted.length > 0 && !missing ? 'Modell 218 hittar inget spel med oddsen just nu.' : 'Ingen lina har +EV med oddsen just nu.'}</p>}
        {plus.length > SHOWN && <button type="button" className="builder-more" onClick={() => setShowAll(!showAll)}>{showAll ? 'Visa färre' : `Visa alla ${plus.length}`}</button>}
      </section>

      {groupBy(offers, (offer) => offer.statKey ?? '').map(([statKey, all]) => {
        const periods = groupBy(all, (offer) => offer.period ?? '').map(([key]) => key);
        const period = periods.find((key) => key === picks[statKey]?.period) ?? periods[0]!;
        const inPeriod = all.filter((offer) => (offer.period ?? '') === period);
        const scopes = groupBy(inPeriod, scopeOf).map(([key]) => key);
        const scope = scopes.find((key) => key === picks[statKey]?.scope) ?? scopes[0]!;
        const rows = inPeriod.filter((offer) => scopeOf(offer) === scope);
        // Unibet offers no under on some statistics, so that column only shows where it exists.
        const under = rows.some((offer) => offer.underOdds !== null);
        const actual = data.actualStats?.find((row) => row.statKey === statKey && row.period === period && (row.scope === 'all' ? 'total' : row.scope) === scope)?.actualValue ?? null;
        const pick = (change: Partial<{ scope: string; period: string }>) => setPicks({ ...picks, [statKey]: { scope, period, ...change } });
        return (
          <details className="analytics-panel builder-group" open key={statKey}>
            <summary><h2>{nameOf(statKey)}</h2></summary>
            {rows.some((offer) => offer.valueModel === 'formula' && !echoes(offer)) && <p className="builder-note">Räknat med en gammal formel som träffat sämre än Unibets odds. Vi har ingen tränad modell här, så lita inte på EV.</p>}
            {rows.some((offer) => onlyToday.has(offer.offerKey)) ? <p className="builder-note">Modell 218 räknar inte på {period === 'ALL' ? 'alla linor här' : 'halvlekar'}. Välj Dagens modell för att se EV.</p>
              : rows.every((offer) => !offer.valueModel || echoes(offer)) && <p className="builder-note">{rows.some(echoes) ? 'Vi har ingen egen siffra här, bara Unibets odds.' : 'Ingen modell har räknat på den här matchen.'}</p>}
            <div className="builder-picks">
              <Picker label={`Lag för ${nameOf(statKey).toLowerCase()}`} value={scope} options={scopes.map((key) => [key, target(key)])} onChange={(value) => pick({ scope: value })} />
              {actual !== null && <span className="builder-actual">Blev {actual}{statKey === 'yellowCards' && ' gula'}</span>}
              <Picker label={`Period för ${nameOf(statKey).toLowerCase()}`} value={period} options={periods.map((key) => [key, PERIODS[key] ?? key])} onChange={(value) => pick({ period: value })} />
            </div>
            <table className="builder-lines" aria-label={`${nameOf(statKey)}, ${PERIODS[period] ?? period}, ${target(scope)}`}>
              <thead><tr><th scope="col"><span className="sr-only">Lina</span></th><th scope="col">Över</th>{under && <th scope="col">Under</th>}<th scope="col">Gick över</th></tr></thead>
              <tbody>{rows.map((offer) => (
                <tr key={offer.offerKey}><th scope="row">{lineOf(offer)}</th>{cell(offer, 'over')}{under && cell(offer, 'under')}<td>{hits(offer)}</td></tr>
              ))}</tbody>
            </table>
          </details>
        );
      })}
    </div>
  );
}
