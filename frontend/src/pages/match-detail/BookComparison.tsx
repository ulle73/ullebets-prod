import { groupBy, odds, statNames, when, type CountStat } from '../../domain/count-bets';
import { compareBooks, type OtherLines } from '../../domain/other-books';
import type { MarketOffer } from '../../domain/types';

/** Unibet and bet365 on the same line, so the visitor can take the higher odds. */
export function BookComparison({ offers, other, homeName, awayName }: { offers: MarketOffer[]; other: OtherLines | null | undefined; homeName: string; awayName: string }) {
  const rows = other ? compareBooks(offers, other) : [];
  if (!other || !rows.some((row) => row.unibet !== null)) return null;
  const updated = offers.map((offer) => offer.updatedAt).filter((at) => at !== null).sort().at(-1);
  const count = (best: 'unibet' | 'bet365') => rows.filter((row) => row.best === best).length;
  const [unibet, bet365] = [count('unibet'), count('bet365')];
  const target = (scope: string) => (scope === 'home' ? homeName : scope === 'away' ? awayName : 'Hela matchen');
  return (
    <section id="jamfor" className="analytics-panel book-comparison" aria-label="Unibet mot bet365">
      <header className="analytics-section-title"><h2>Unibet mot bet365</h2></header>
      <p className="habit-note">
        {unibet + bet365 > 0 ? `Unibet betalar mest på ${unibet} och bet365 på ${bet365} av spelen båda har. ` : ''}
        Unibet hämtades {updated ? when(updated) : 'vid okänd tid'} och bet365 {when(other.at)}.{unibet + bet365 === 0 ? ' Det är för långt isär för att säga vem som betalar mest.' : ''} Kolla alltid oddset innan du spelar.
      </p>
      <table>
        <thead><tr><th scope="col">Spel</th><th scope="col">Unibet</th><th scope="col">bet365</th><th scope="col">Jämnt vid</th></tr></thead>
        {groupBy(rows, (row) => `${row.statKey} ${row.scope}`).map(([key, group]) => (
          <tbody key={key}>
            <tr><th scope="rowgroup" colSpan={4}>{statNames[group[0]!.statKey as CountStat] ?? group[0]!.statKey} · {target(group[0]!.scope)}</th></tr>
            {group.map((row) => (
              <tr key={row.key}>
                <th scope="row">{row.side === 'over' ? 'Över' : 'Under'} {row.line.toLocaleString('sv-SE')}</th>
                <td className={row.best === 'unibet' ? 'is-best' : undefined}>{row.unibet === null ? '—' : odds(row.unibet)}{row.best === 'unibet' && <> <span className="sr-only">högst</span></>}</td>
                <td className={row.best === 'bet365' ? 'is-best' : undefined}>{odds(row.bet365)}{row.best === 'bet365' && <> <span className="sr-only">högst</span></>}</td>
                <td>{row.even === null ? '—' : odds(row.even)}</td>
              </tr>
            ))}
          </tbody>
        ))}
      </table>
      <p className="habit-note"><b>Jämnt vid</b> är oddset där spelet går plus minus noll om Modell 218 har rätt. Under det är spelet inte värt att ta hos något bolag. Modellen är inte bevisad.</p>
    </section>
  );
}
