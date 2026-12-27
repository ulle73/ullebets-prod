import { bookNames, books, type Bookmaker, type CountBet } from '../domain/count-bets';
import { BetGroup } from './BetRow';

/** The bookmaker's name in its own colours, so that it is seen at a glance whose odds a bet was made at. */
export const BookMark = ({ book }: { book: Bookmaker }) => <span className={`book-mark book-mark--${book}`}>{bookNames[book]}</span>;

const kinds = (bets: CountBet[]) => new Set(bets.map((bet) => bet.stat)).size;

/** The bets of one match in two columns, Unibet to the left and bet365 to the right. On a phone they lie under each other. */
export function BookColumns({ bets, since = null, silent = {} }: { bets: Record<Bookmaker, CountBet[]>; since?: number | null; /** What to say of a bookmaker whose bets are not here yet. */ silent?: Partial<Record<Bookmaker, string>> }) {
  return (
    <div className="book-columns">
      {books.map((book) => (
        <section className={`book-column book-column--${book}`} aria-label={bookNames[book]} key={book}>
          <header><BookMark book={book} /><span>{silent[book] ?? (bets[book].length ? `${kinds(bets[book])} spel` : 'Inget spel')}</span></header>
          <BetGroup bets={bets[book]} since={since} />
        </section>
      ))}
    </div>
  );
}
