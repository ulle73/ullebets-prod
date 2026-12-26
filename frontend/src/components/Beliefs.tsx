import { Link } from 'react-router-dom';
import { BELIEFS, VERDICTS } from '../domain/beliefs';

/** Common beliefs with our verdict, the number behind it and how much it rests on. */
export function Beliefs() {
  return (
    <>
      <ul className="beliefs">
        {BELIEFS.map((belief) => (
          <li key={belief.claim}>
            <header><h2>{belief.claim}</h2><span className={`beliefs__verdict is-${belief.verdict}`}>{VERDICTS[belief.verdict]}</span></header>
            <div className="beliefs__figure"><strong>{belief.figure}</strong><span>{belief.measure}</span></div>
            <div>
              <p>{belief.text}{belief.link && <> <Link to={belief.link.to}>{belief.link.label}</Link></>}</p>
              <small>{belief.basis}</small>
            </div>
          </li>
        ))}
      </ul>
      <p className="habit-note">Att något stämmer betyder inte att det går att tjäna på. Unibet känner också till det, och oddsen är ofta satta efter det. Räknat den 26 december 2026 på sju ligor. Championship och Eredivisie är inte med.</p>
    </>
  );
}
