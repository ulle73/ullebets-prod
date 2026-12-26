import { when, type CountProof, type ProofPart } from '../domain/count-bets';

const crowns = (value: number) => (value >= 1000 ? 'över 1\u00a0000 kr' : `${value.toLocaleString('sv-SE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} kr`);

function Card({ title, part, limit, usual, text }: { title: string; part: ProofPart; limit: number; usual: number; text: string }) {
  const proven = part.highest >= limit;
  // The amount multiplies, so equal steps on the bar are equal factors.
  const width = Math.min(1, Math.max(0, Math.log(part.amount) / Math.log(limit))) * 100;
  return (
    <section className="closing-card proof-card" aria-label={title}>
      <h3>{title}</h3>
      <div className="closing-record">
        <p className="closing-record__share"><strong>{crowns(part.amount)}</strong><span className={proven ? 'is-won' : undefined}>{proven ? 'Bevisat' : part.matches ? 'Inte bevisat än' : 'Har inte börjat än'}</span></p>
        <div className="proof-bar" role="img" aria-label={`${crowns(part.amount)} av ${limit} kr`}><span style={{ width: `${width}%` }} /></div>
        <div className="proof-scale" aria-hidden="true"><span>1 kr</span><span>{limit} kr = bevisat</span></div>
        <p>{part.matches} {part.matches === 1 ? 'match' : 'matcher'} hittills. Det brukar ta ungefär {usual}.</p>
        <p>{text}</p>
      </div>
    </section>
  );
}

const fromDay = (iso: string) => new Date(iso).toLocaleDateString('sv-SE', { timeZone: 'UTC', day: 'numeric', month: 'long' });

/** Whether model 218 knows something the price does not. Counted every night on new matches only. */
export function ProofPanel({ proof }: { proof: CountProof | null | undefined }) {
  // Before the first night there is nothing stored. Both amounts start at one crown.
  const start: ProofPart = { matches: 0, amount: 1, highest: 1 };
  const { results, move, limit }: Pick<CountProof, 'results' | 'move' | 'limit'> = proof ?? { results: start, move: { ...start, alarm: false }, limit: 20 };
  const broken = move.alarm || (move.matches >= 60 && move.amount < 1);
  return (
    <section className="bet-day" aria-labelledby="proof-title">
      <h2 id="proof-title">Vet Modell 218 något som Unibet inte vet?</h2>
      <p className="bets-trained">Vi låtsas satsa 1 krona på att svaret är ja. Vet modellen inget extra växer kronan inte. När den har blivit {limit} kronor är det bevisat, med högst 5 % risk för slump.</p>
      {broken && <p className="proof-alarm" role="alert">Varning: oddsen rör sig inte längre åt modellens håll. Vänta med att spela tills felet är hittat.</p>}
      <div className="closing-grid">
        <Card title="Oddsen rör sig åt vårt håll" part={move} limit={limit} usual={40} text="Jämför Unibets första och sista pris. Ger svar snabbast." />
        <Card title="Resultaten ger oss rätt" part={results} limit={limit} usual={350} text="Jämför vår gissning med Unibets första pris när matchen är spelad." />
      </div>
      <p className="bets-explain">Ett bevis betyder att modellen vet något som saknas i priset. Det är inte samma sak som vinst, för vi måste också slå Unibets marginal. {proof ? `Bara nya matcher från ${fromDay(proof.begin)} räknas. Senast räknat ${when(proof.measuredAt)}.` : 'Bara nya matcher från 26 december räknas. Räkningen görs varje natt.'}</p>
    </section>
  );
}
