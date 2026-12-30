import { closeSide, odds, type CloseSide, type CountBet } from '../domain/count-bets';

const words: Record<CloseSide, string> = { better: 'Vi slog sista oddset', near: 'Sista oddset var typ samma', same: 'Sista oddset var detsamma', worse: 'Sista oddset var bättre' };

/** How our odds stood against the last ones before kickoff. */
export function LastOddsNote({ bet }: { bet: Pick<CountBet, 'odds' | 'line' | 'closingOdds' | 'closingMoved'> }) {
  if (bet.closingMoved) {
    const line = (value: number) => value.toLocaleString('sv-SE');
    return <p className="bet-row__note">bet365 flyttade gränsen från {line(bet.line)} till {line(bet.closingMoved.line)}. Omräknat till vår gräns var sista oddset ungefär {odds(bet.closingMoved.odds)}, mot våra {odds(bet.odds)}.</p>;
  }
  if (bet.closingOdds === null) return null;
  const side = closeSide(bet.odds / bet.closingOdds - 1);
  return <p className="bet-row__note"><strong className={`close-${side}`}>{words[side]}</strong>: {odds(bet.odds)} mot {odds(bet.closingOdds)}.</p>;
}
