import { BookmarkPlus, Trash2 } from 'lucide-react';
import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { EntityLink } from '../components/EntityLink';
import { PageHeader } from '../components/PageHeader';
import { StateNotice } from '../components/StateNotice';
import { useDashboard, useMatches } from '../data/queries';
import { readWatchlist, writeWatchlist, type WatchReference } from '../data/watchlist-storage';
import { formatKickoff } from '../domain/formatters';

export function WatchlistPage() {
  const [items, setItems] = useState<WatchReference[]>(() => readWatchlist());
  const dashboard = useDashboard();
  const savedMatchIds = useMemo(
    () => items.filter((item) => item.kind === 'match').map((item) => item.id),
    [items],
  );
  const resolvedMatches = useMatches(savedMatchIds);
  const resolvedById = new Map((resolvedMatches.data?.matches ?? []).map((match) => [match.matchKey, match]));

  const update = (next: WatchReference[]) => {
    writeWatchlist(next);
    setItems(next);
  };
  const addMatch = (id: string) => {
    if (items.some((item) => item.kind === 'match' && item.id === id)) return;
    update([...items, { kind: 'match', id }]);
  };

  const availableMatches = (dashboard.data?.matches ?? []).filter((match) => !items.some((item) => item.kind === 'match' && item.id === match.matchKey));
  return (
    <div className="page-stack">
      <PageHeader eyebrow="Dina matcher" title="Watchlist" subtitle="Matcher du vill hålla koll på. Listan sparas bara i den här webbläsaren." />
      {resolvedMatches.isError ? <StateNotice state="failed" title="Bevakade matcher kunde inte hämtas" detail="De ligger kvar i listan. Försök igen om en stund." /> : null}
      {items.length === 0 ? <StateNotice state="empty" title="Du bevakar inga matcher än" detail="Tryck på Bevaka vid en match, så samlas den här." /> : (
        <section className="watch-list" aria-label="Bevakade matcher">
          {items.map((item) => {
            const match = item.kind === 'match' ? resolvedById.get(item.id) : undefined;
            return (
              <article className="watch-row" key={`${item.kind}:${item.id}`}>
                <div>
                  {match ? (
                    <>
                      <strong><EntityLink kind="match" id={match.matchKey}>{match.homeTeamName ?? 'Okänt lag'} – {match.awayTeamName ?? 'Okänt lag'}</EntityLink></strong>
                      <small>
                        <EntityLink kind="league" id={match.leagueKey}>{match.leagueName ?? 'Liga saknas'}</EntityLink>
                        {' · '}{match.startTime ? formatKickoff(match.startTime) : 'Tid saknas'}
                      </small>
                    </>
                  ) : (
                    <><strong>{item.id}</strong><small>{resolvedMatches.isLoading ? 'Hämtar matchen' : 'Matchen hittades inte'}</small></>
                  )}
                </div>
                <button className="icon-button" type="button" aria-label={`Ta bort ${match ? `${match.homeTeamName} – ${match.awayTeamName}` : item.id}`} onClick={() => update(items.filter((candidate) => !(candidate.kind === item.kind && candidate.id === item.id)))}><Trash2 size={16} /></button>
              </article>
            );
          })}
        </section>
      )}
      {dashboard.isError ? <StateNotice state="failed" title="Dagens matcher kunde inte hämtas" detail="Det du redan bevakar är kvar." /> : null}
      {availableMatches.length ? (
        <section className="product-section">
          <div className="section-heading"><h2>Dagens matcher</h2></div>
          <div className="watch-list">{availableMatches.map((match) => (
            <article className="watch-row" key={match.matchKey}>
              <div>
                <strong><EntityLink kind="match" id={match.matchKey}>{match.homeTeamName ?? 'Okänt lag'} – {match.awayTeamName ?? 'Okänt lag'}</EntityLink></strong>
                <small><EntityLink kind="league" id={match.leagueKey}>{match.leagueName ?? 'Liga saknas'}</EntityLink>{match.startTime && ` · ${formatKickoff(match.startTime)}`}</small>
              </div>
              <button className="primary-button" type="button" onClick={() => addMatch(match.matchKey)}><BookmarkPlus size={15} />Bevaka</button>
            </article>
          ))}</div>
        </section>
      ) : null}
      <p className="habit-note">Vill du följa ett lag i stället? Öppna laget och tryck på Följ laget, så finns matcherna under <Link to="/matcher?spel=mina">Mina lag</Link>.</p>
    </div>
  );
}
