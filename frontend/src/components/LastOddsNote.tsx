import { odds, type CountBet } from '../domain/count-bets';

/** How our odds stood against the last ones before kickoff. */
export function LastOddsNote({ bet }: { bet: Pick<CountBet, 'odds' | 'line' | 'closingOdds' | 'closingMoved'> }) {
  if (bet.closingMoved) {
    const line = (value: number) => value.toLocaleString('sv-SE');
    return <p className="bet-row__note">bet365 flyttade gränsen från {line(bet.line)} till {line(bet.closingMoved.line)}. Omräknat till vår gräns var sista oddset ungefär {odds(bet.closingMoved.odds)}, mot våra {odds(bet.odds)}.</p>;
  }
  if (bet.closingOdds === null) return null;
  return <p className="bet-row__note">{bet.odds > bet.closingOdds ? 'Vi slog sista oddset' : bet.odds < bet.closingOdds ? 'Sista oddset var bättre' : 'Sista oddset var detsamma'}: {odds(bet.odds)} mot {odds(bet.closingOdds)}.</p>;
}
