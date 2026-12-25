import { Fragment, useState } from 'react';
import { StateNotice } from '../../components/StateNotice';
import { count, groupBy, percent, when } from '../../domain/count-bets';
import { formatOdds } from '../../domain/formatters';
import type { ActualStatRow, MarketOffer, MatchDetailResponse, TeamProfileSummary } from '../../domain/types';

type Side = 'over' | 'under';
type Choice = { offer: MarketOffer; side: Side };

const NAMES: Record<string, string> = {
  cornerKicks: 'Hörnor', totalShots: 'Skott', totalShotsOnGoal: 'Skott', shotsOnGoal: 'Skott på mål', yellowCards: 'Kort', offsides: 'Offside', fouls: 'Frisparkar',
};
const PERIODS: Record<string, string> = { ALL: 'Hela matchen', '1ST': 'Första halvlek', '2ND': 'Andra halvlek' };
// Same order as the odds sites: home team, the whole match, away team.
const SCOPES = ['home', 'total', 'all', 'away'];
const SHOWN = 8;

const place = (list: string[], value: string | null) => (value !== null && list.includes(value) ? list.indexOf(value) : list.length);
const oddsOf = ({ offer, side }: Choice) => (side === 'over' ? offer.overOdds : offer.underOdds);
const evOf = ({ offer, side }: Choice) => (side === 'over' ? offer.overEv : offer.underEv) ?? null;
const chanceOf = ({ offer, side }: Choice) => (side === 'over' ? offer.overProbability : offer.underProbability) ?? null;
const keyOf = ({ offer, side }: Choice) => `${offer.offerKey}:${side}`;
const lineOf = (offer: MarketOffer) => offer.line?.toLocaleString('sv-SE') ?? '—';
const nameOf = (stat: string | null) => NAMES[stat ?? ''] ?? stat ?? 'Okänt';
const tone = (ev: number | null) => (ev === null ? '' : ev > 0 ? ' is-plus' : ' is-minus');

/** How often the line was beaten in the team's earlier matches at the same venue. */
function hits(profile: TeamProfileSummary | null, { offer, side }: Choice): string | null {
  const history = profile?.statistics?.for?.[offer.statKey ?? '']?.[offer.period ?? '']?.history ?? [];
  const whole = offer.scope !== 'home' && offer.scope !== 'away';
  const values = history.flatMap(({ val, oppVal }) => (typeof val !== 'number' ? [] : !whole ? [val] : typeof oppVal === 'number' ? [val + oppVal] : []));
  const line = offer.line;
  if (!values.length || line === null) return null;
  return `${values.filter((value) => (side === 'over' ? value > line : value < line)).length} av ${values.length}`;
}

export function BetBuilder({ data, homeName, awayName }: { data: MatchDetailResponse; homeName: string; awayName: string }) {
  const [chosen, setChosen] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(false);
  const offers = [...data.marketOffers].sort((a, b) => place(Object.keys(NAMES), a.statKey) - place(Object.keys(NAMES), b.statKey)
    || place(Object.keys(PERIODS), a.period) - place(Object.keys(PERIODS), b.period) || place(SCOPES, a.scope) - place(SCOPES, b.scope) || (a.line ?? 0) - (b.line ?? 0));
  if (!offers.length) return <section className="analytics-panel analytics-panel--padded"><StateNotice state="empty" title="Inga odds än" detail="Unibet har inte släppt odds på den här matchen, eller så har vi inte hämtat dem än." /></section>;

  const target = (scope: string | null) => (scope === 'home' ? homeName : scope === 'away' ? awayName : 'Totalt');
  const title = ({ offer, side }: Choice) => `${side === 'over' ? 'Över' : 'Under'} ${lineOf(offer)} ${nameOf(offer.statKey).toLowerCase()}`;
  const plus = offers.filter((offer) => offer.valueModel === 'count')
    .flatMap((offer): Choice[] => [{ offer, side: 'over' }, { offer, side: 'under' }])
    .filter((row) => (evOf(row) ?? 0) > 0).sort((a, b) => (evOf(b) ?? 0) - (evOf(a) ?? 0));
  const updated = offers.map((offer) => offer.updatedAt ?? '').sort().at(-1);

  const cell = (offer: MarketOffer, side: Side) => {
    const row = { offer, side };
    const price = oddsOf(row);
    const ev = evOf(row);
    if (price === null) return <td><span className="builder-cell builder-cell--none">—</span></td>;
    return (
      <td>
        <button type="button" className={`builder-cell${offer.valueModel === 'count' ? tone(ev) : ' is-old'}`} aria-pressed={chosen === keyOf(row)}
          aria-label={`${title(row)}, ${target(offer.scope)}, odds ${formatOdds(price)}, ${ev === null ? 'EV saknas' : `EV ${percent(ev)}`}`}
          onClick={() => setChosen(chosen === keyOf(row) ? null : keyOf(row))}>
          <strong>{formatOdds(price)}</strong><span>{ev === null ? 'EV saknas' : percent(ev)}</span>
        </button>
      </td>
    );
  };

  const detail = (row: Choice) => {
    const chance = chanceOf(row);
    const facts: [string, string | null][] = [
      ['Odds', formatOdds(oddsOf(row))],
      ['EV', evOf(row) === null ? null : percent(evOf(row))],
      ['Vår chans', chance === null ? null : `${Math.round(chance * 100)} %`],
      ['Odds utan EV', chance ? formatOdds(1 / chance) : null],
      ['Vi väntar oss', typeof row.offer.expected === 'number' ? count(row.offer.expected) : null],
      ...(row.offer.scope !== 'away' ? [[`${homeName} hemma`, hits(data.teamProfiles?.home ?? null, row)] as [string, string | null]] : []),
      ...(row.offer.scope !== 'home' ? [[`${awayName} borta`, hits(data.teamProfiles?.away ?? null, row)] as [string, string | null]] : []),
    ];
    return (
      <div className="builder-detail" role="status">
        <strong>{title(row)} · {target(row.offer.scope)}</strong>
        <dl>{facts.map(([label, value]) => value && <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
      </div>
    );
  };

  return (
    <div className="builder">
      <section className="analytics-panel analytics-panel--padded builder-top" aria-label="Alla +EV">
        <header><h2>Alla +EV</h2><p>Oddsen är hämtade {updated ? when(updated) : 'vid okänd tid'}. EV är modellens uträkning, inte en bevisad vinst.</p></header>
        {plus.length ? (
          <ul>
            {(showAll ? plus : plus.slice(0, SHOWN)).map((row) => (
              <li key={keyOf(row)}>
                <span><strong>{title(row)}</strong><small>{target(row.offer.scope)} · {(PERIODS[row.offer.period ?? ''] ?? '').toLowerCase()}</small></span>
                <b>{formatOdds(oddsOf(row))}</b><em>{percent(evOf(row))}</em>
              </li>
            ))}
          </ul>
        ) : <p className="builder-empty">Ingen lina har +EV med oddsen just nu.</p>}
        {plus.length > SHOWN && <button type="button" className="builder-more" onClick={() => setShowAll(!showAll)}>{showAll ? 'Visa färre' : `Visa alla ${plus.length}`}</button>}
      </section>

      {groupBy(offers, (offer) => `${offer.statKey}|${offer.period}`).map(([group, rows]) => {
        const { statKey, period } = rows[0]!;
        const picked = rows.flatMap((offer): Choice[] => [{ offer, side: 'over' }, { offer, side: 'under' }]).find((row) => keyOf(row) === chosen);
        const old = rows.some((offer) => offer.valueModel === 'formula');
        const priced = rows.some((offer) => offer.valueModel);
        // Unibet offers no under on some statistics, so that column only shows where it exists.
        const under = rows.some((offer) => offer.underOdds !== null);
        const actual = (scope: string) => data.actualStats?.find((row: ActualStatRow) => row.statKey === statKey && row.period === period
          && (row.scope === scope || (scope === 'total' && row.scope === 'all')))?.actualValue ?? null;
        return (
          <details className="analytics-panel builder-group" open key={group}>
            <summary><h2>{nameOf(statKey)}</h2><span>{PERIODS[period ?? ''] ?? period}</span></summary>
            {old && <p className="builder-note">Räknat med en gammal formel som träffat sämre än Unibets odds. Vi har ingen tränad modell här, så lita inte på EV.</p>}
            {!priced && <p className="builder-note">Ingen modell har räknat på den här matchen.</p>}
            <div className="builder-scopes">
              {groupBy(rows, (offer) => offer.scope ?? '').map(([scope, lines]) => (
                <table key={scope} aria-label={`${nameOf(statKey)}, ${PERIODS[period ?? ''] ?? period}, ${target(scope)}`}>
                  <caption>{target(scope)}{actual(scope) !== null && <span>Blev {actual(scope)}{statKey === 'yellowCards' && ' gula'}</span>}</caption>
                  <thead><tr><th scope="col">Lina</th><th scope="col">Över</th>{under && <th scope="col">Under</th>}</tr></thead>
                  <tbody>{lines.map((offer) => (
                    <Fragment key={offer.offerKey}>
                      <tr><th scope="row">{lineOf(offer)}</th>{cell(offer, 'over')}{under && cell(offer, 'under')}</tr>
                      {picked?.offer === offer && <tr><td colSpan={under ? 3 : 2} className="builder-open">{detail(picked)}</td></tr>}
                    </Fragment>
                  ))}</tbody>
                </table>
              ))}
            </div>
          </details>
        );
      })}
    </div>
  );
}
