import { Link, useSearchParams } from 'react-router-dom';
import { BELIEFS, TOPICS, VERDICTS, type Topic } from '../domain/beliefs';
import { Choice } from './Choice';

/** Common beliefs with our verdict, the number behind it and how much it rests on. */
export function Beliefs() {
  const [params, setParams] = useSearchParams();
  const wanted = params.get('amne') ?? '';
  const topic = wanted in TOPICS ? wanted as Topic : '';
  const change = (value: Topic | '') => setParams((now) => { const next = new URLSearchParams(now); if (value) next.set('amne', value); else next.delete('amne'); return next; }, { replace: true });
  return (
    <>
      <div className="beliefs-topics"><Choice label="Ämne" value={topic} onChange={change} options={[['', 'Alla'], ...(Object.entries(TOPICS) as [Topic, string][])]} /></div>
      <ul className="beliefs">
        {BELIEFS.filter((belief) => !topic || belief.topic === topic).map((belief) => (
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
      <p className="habit-note">Att något stämmer betyder inte att det går att tjäna på. Unibet känner också till det, och oddsen är ofta satta efter det. Räknat den 26 december 2026 på sju ligor där inget annat står. Championship och Eredivisie är bara med när det står alla nio ligor.</p>
    </>
  );
}
