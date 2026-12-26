import { ENDINGS, FEWEST, LEAD_NAMES, LEADS, matchesIn, NEXT_GOAL, type LeadMinute } from '../domain/leads';
import { Choice } from './Choice';

const MINUTES: [LeadMinute, string][] = [['15', '15 min'], ['30', '30 min'], ['45', 'Halvtid'], ['60', '60 min'], ['75', '75 min']];
export type Question = 'end' | 'next';
const QUESTIONS: [Question, string][] = [['end', 'Så slutar matchen'], ['next', 'Nästa mål']];
const SIDES = ['home', 'draw', 'away'] as const;
const ANSWERS = {
  end: { counts: ENDINGS, names: ['Hemmaseger', 'Oavgjort', 'Bortaseger'], label: 'Så slutar matcherna' },
  next: { counts: NEXT_GOAL, names: ['Hemmalaget', 'Inget mer mål', 'Bortalaget'], label: 'Vem som gör nästa mål' },
} as const;
const share = (part: number) => (part > 0 && part < 0.01 ? 'under 1 %' : `${Math.round(100 * part)} %`);

/** How matches end and who scores next from the score at a minute, all teams together. */
export function Leads({ minute, onMinute, question, onQuestion }: { minute: LeadMinute; onMinute: (value: LeadMinute) => void; question: Question; onQuestion: (value: Question) => void }) {
  const { counts, names, label } = ANSWERS[question];
  const rows = LEADS.map((lead) => ({ lead, endings: counts[minute][lead], matches: matchesIn(counts[minute][lead]) }));
  const few = rows.filter((row) => row.matches < FEWEST);
  return (
    <>
      <Choice label="Vad du vill veta" value={question} onChange={onQuestion} options={QUESTIONS} />
      <Choice label="Ställningen vid" value={minute} onChange={onMinute} options={MINUTES} />
      <ul className="leads" aria-label={label}>
        {rows.filter((row) => row.matches >= FEWEST).map(({ lead, endings, matches }) => (
          <li key={lead}>
            <header><h2>{LEAD_NAMES[lead]}</h2><small>{matches} matcher</small></header>
            <div className="leads__bar" aria-hidden="true">{SIDES.map((key, i) => endings[i]! > 0 && <span key={key} className={`is-${key}`} style={{ flexGrow: endings[i]! }} />)}</div>
            <dl>{SIDES.map((key, i) => <div key={key} className={`is-${key}`}><dt>{names[i]}</dt><dd>{share(endings[i]! / matches)}</dd></div>)}</dl>
          </li>
        ))}
      </ul>
      {few.length > 0 && <p className="habit-note">Visas inte, för få matcher: {few.map((row) => LEAD_NAMES[row.lead].toLocaleLowerCase('sv-SE')).join(', ')}.</p>}
      {question === 'next' && <p className="habit-note">Tilläggstiden räknas med. ”Inget mer mål” betyder att ställningen står sig matchen ut.</p>}
      <p className="habit-note">Alla lag tillsammans, även matcher med rött kort. {question === 'end'
        ? 'Ett starkt lag håller ledningen oftare och ett svagt mer sällan. För en viss match kan du öppna matchen och använda Räkna live, som tar hänsyn till lagen. Om vissa lag är extra bra på att hålla en ledning går inte att säga än: vi har för få matcher per lag.'
        : 'Ett starkt lag gör nästa mål oftare och ett svagt mer sällan. Vi har provat att räkna fram chansen för en viss match, men den klarade inte vårt test och visas därför inte.'} Räknat den 26 december 2026 på 1 486 matcher i sju ligor. Championship och Eredivisie är inte med.</p>
    </>
  );
}
