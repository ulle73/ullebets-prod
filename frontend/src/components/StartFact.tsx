import { useState } from 'react';
import { Link } from 'react-router-dom';
import { BELIEFS, VERDICTS } from '../domain/beliefs';

const LISTS = [
  { to: '/statistik?visa=skyttar', label: 'Vilka skjuter mest?' },
  { to: '/statistik?visa=kort', label: 'Vilka får flest kort?' },
  { to: '/statistik?visa=kort&del=orsaker', label: 'Varför får spelare gult kort?' },
  { to: '/statistik?visa=tur', label: 'Vilka lag har haft tur?' },
  { to: '/statistik?visa=avgift', label: 'Vad tar Unibet på varje spel?' },
  { to: '/statistik?visa=avgift#odds-size', label: 'Är låga odds bättre än höga?' },
  { to: '/statistik?visa=tidigt', label: 'Blir oddset bättre om du väntar?' },
  { to: '/statistik?visa=kombinera', label: 'Vilka spel hör ihop?' },
];

/** A new claim every day, and the way to the statistics. */
export function StartFact() {
  const [day] = useState(() => Math.floor(Date.now() / 86_400_000));
  const belief = BELIEFS[day % BELIEFS.length]!;
  return (
    <section className="start-card start-card--fact" aria-label="Stämmer det?">
      <header><h2>Stämmer det?</h2><Link to="/statistik?visa=myter">Alla {BELIEFS.length} påståenden</Link></header>
      <div className="start-fact">
        <div className="beliefs__figure"><strong>{belief.figure}</strong><span>{belief.measure}</span></div>
        <div>
          <h3>{belief.claim}</h3>
          <p><span className={`beliefs__verdict is-${belief.verdict}`}>{VERDICTS[belief.verdict]}.</span> {belief.text}</p>
        </div>
      </div>
      <ul className="start-lists">{LISTS.map((list) => <li key={list.to}><Link to={list.to}>{list.label}</Link></li>)}</ul>
    </section>
  );
}
