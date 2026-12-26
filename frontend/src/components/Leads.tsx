import { ENDINGS, FEWEST, LEAD_NAMES, LEADS, LEFT, matchesIn, NEXT_GOAL, type LeadMinute } from '../domain/leads';
import { Choice } from './Choice';

const MINUTES: [LeadMinute, string][] = [['15', '15 min'], ['30', '30 min'], ['45', 'Halvtid'], ['60', '60 min'], ['75', '75 min']];
export type Question = 'end' | 'next' | 'left';
const QUESTIONS: [Question, string][] = [['end', 'Så slutar matchen'], ['next', 'Nästa mål'], ['left', 'Kvar av matchen']];
const SIDES = ['home', 'draw', 'away'] as const;
const ANSWERS = {
  end: { counts: ENDINGS, names: ['Hemmaseger', 'Oavgjort', 'Bortaseger'], label: 'Så slutar matcherna' },
  next: { counts: NEXT_GOAL, names: ['Hemmalaget', 'Inget mer mål', 'Bortalaget'], label: 'Vem som gör nästa mål' },
} as const;
const share = (part: number) => (part > 0 && part < 0.01 ? 'under 1 %' : `${Math.round(100 * part)} %`);

const decimals = (value: number) => value.toLocaleString('sv-SE', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

/** What an average match still has to give at a minute. */
function WhatIsLeft({ minute }: { minute: LeadMinute }) {
  return (
    <>
      <ul className="leads leads--left" aria-label="Så mycket är kvar">
        {LEFT.map(({ name, total, left }) => ({ name, total, value: left[minute] })).filter((row): row is typeof row & { value: number } => row.value !== undefined).map(({ name, total, value }) => (
          <li key={name}>
            <h2>{name}</h2>
            <p><strong>{decimals(value)}</strong> kvar av {decimals(total)}</p>
            <div className="leads__bar" aria-hidden="true"><span className="is-home" style={{ flexGrow: value }} /><span className="is-gone" style={{ flexGrow: total - value }} /></div>
            <b>{share(value / total)}</b>
          </li>
        ))}
      </ul>
      <p className="habit-note">Snitt för båda lagen tillsammans, alla ställningar, med tilläggstid. Korten kommer sent: i paus har bara en tredjedel av dem kommit, men nästan hälften av skotten.{minute !== '45' && ' Hörnor, frisparkar och inkast har vi bara per halvlek, så de visas vid halvtid.'}</p>
      <p className="habit-note">Ett snitt räcker inte för att spela på. Unibets liveodds räknar också med klockan. För en viss match kan du öppna matchen och använda Räkna live, som tar hänsyn till lagen och ställningen. Räknat den 26 december 2026 på ungefär 1 490 matcher i sju ligor{minute === '45' && ', för hörnor, frisparkar och inkast på 1 900 matcher i alla nio'}.</p>
    </>
  );
}

/** How matches end and who scores next from the score at a minute, all teams together. */
export function Leads({ minute, onMinute, question, onQuestion }: { minute: LeadMinute; onMinute: (value: LeadMinute) => void; question: Question; onQuestion: (value: Question) => void }) {
  const choices = (
    <>
      <Choice label="Vad du vill veta" value={question} onChange={onQuestion} options={QUESTIONS} />
      <Choice label={question === 'left' ? 'Kvar vid' : 'Ställningen vid'} value={minute} onChange={onMinute} options={MINUTES} />
    </>
  );
  if (question === 'left') return <>{choices}<WhatIsLeft minute={minute} /></>;
  const { counts, names, label } = ANSWERS[question];
  const rows = LEADS.map((lead) => ({ lead, endings: counts[minute][lead], matches: matchesIn(counts[minute][lead]) }));
  const few = rows.filter((row) => row.matches < FEWEST);
  return (
    <>
      {choices}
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
