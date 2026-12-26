import { AFTER_SPELL, DOUBLE_CHANGE, ENDINGS, FEWEST, LEAD_NAMES, LEADS, LEFT, matchesIn, NEXT_GOAL, type LeadMinute } from '../domain/leads';
import { Choice, ChoiceOrList } from './Choice';
import { HalfCarryTable } from './HalfCarryTable';

const MINUTES: [LeadMinute, string][] = [['15', '15 min'], ['30', '30 min'], ['45', 'Halvtid'], ['60', '60 min'], ['75', '75 min']];
export type Question = 'end' | 'next' | 'left' | 'half' | 'spell' | 'change';
const QUESTIONS: [Question, string][] = [['end', 'Så slutar matchen'], ['next', 'Nästa mål'], ['left', 'Kvar av matchen'], ['half', 'Efter paus'], ['spell', 'Efter tryck'], ['change', 'Efter dubbelbyte']];
const SIDES = ['home', 'draw', 'away'] as const;
const ANSWERS = {
  end: { counts: ENDINGS, names: ['Hemmaseger', 'Oavgjort', 'Bortaseger'], label: 'Så slutar matcherna' },
  next: { counts: NEXT_GOAL, names: ['Hemmalaget', 'Inget mer mål', 'Bortalaget'], label: 'Vem som gör nästa mål' },
} as const;
const share = (part: number) => (part > 0 && part < 0.01 ? 'under 1 %' : `${Math.round(100 * part)} %`);

/** The questions whose answer is the same at every minute. */
const NO_MINUTE: Question[] = ['half', 'spell', 'change'];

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
      <p className="habit-note">Ett snitt räcker inte för att spela på. Unibets liveodds räknar också med klockan. För en viss match kan du öppna matchen och använda Räkna live, som tar hänsyn till lagen och ställningen. Räknat den 26 december 2026 på ungefär 1&nbsp;490 matcher i sju ligor{minute === '45' && ', för hörnor, frisparkar och inkast på 1\u00a0900 matcher i alla nio'}.</p>
    </>
  );
}

/** Whether a spell of shots leads to a goal. */
function AfterSpell() {
  const text = (value: number, digits: number) => value.toLocaleString('sv-SE', { minimumFractionDigits: digits, maximumFractionDigits: digits });
  return (
    <>
      <p className="habit-note leads-answer"><strong>Tryck ger inte fler mål.</strong> Ett lag som har skjutit tre gånger eller mer på tio minuter gör mål de följande tio ungefär lika ofta som laget brukar i samma läge. Det skjuter däremot lite mer.</p>
      <div className="bet-table bet-table--stack after-spell">
        <table>
          <thead><tr><th scope="col">Senaste 10 minuterna</th><th scope="col">Gör mål nästa 10</th><th scope="col">Skott nästa 10</th></tr></thead>
          <tbody>
            {AFTER_SPELL.map((row) => (
              <tr key={row.shots}>
                <th scope="row">{row.shots}<span>{row.times.toLocaleString('sv-SE')} tillfällen</span></th>
                <td data-label="Gör mål nästa 10"><strong>{text(row.scored, 1)}&nbsp;%</strong><small>väntat {text(row.scoredExpected, 1)}&nbsp;%</small></td>
                <td data-label="Skott nästa 10"><strong>{text(row.next, 2)}</strong><small>väntat {text(row.nextExpected, 2)}</small></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="habit-note">”Väntat” räknas på minuten, ställningen och hur bra lagen är, utan att titta på de senaste tio minuterna. Lag som trycker på är ofta de bättre lagen, därför är även det väntade högre för dem.</p>
      <p className="habit-note">Prövat den 26 december 2026 på 558 matcher från 15 september, utan rött kort, i sju ligor. Championship och Eredivisie är inte med. Vi har inte sparat Unibets liveodds, så vi vet inte om de sänks för mycket när ett lag trycker på.</p>
    </>
  );
}

/** Whether a team plays better after two or more changes at once. */
function AfterChange() {
  const text = (value: number) => value.toLocaleString('sv-SE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return (
    <>
      <p className="habit-note leads-answer"><strong>Efter ett dubbelbyte blir det fler skott, men inte fler mål.</strong> Tränaren byter ofta när laget är pressat. Efteråt skjuter laget 8&nbsp;% mer än väntat och släpper till 7&nbsp;% färre skott.</p>
      <div className="bet-table bet-table--stack after-spell">
        <table>
          <thead><tr><th scope="col">Snitt per lag</th><th scope="col">15 min före bytet</th><th scope="col">15 min efter bytet</th></tr></thead>
          <tbody>
            {DOUBLE_CHANGE.map((row) => (
              <tr key={row.name}>
                <th scope="row">{row.name}</th>
                <td data-label="15 min före bytet"><strong>{text(row.before)}</strong><small>väntat {text(row.beforeExpected)}</small></td>
                <td data-label="15 min efter bytet"><strong>{text(row.after)}</strong><small>väntat {text(row.afterExpected)}</small></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="habit-note">Skillnaden är liten: ungefär ett extra skott på vart femte dubbelbyte. Målen blev som väntat åt båda håll.</p>
      <p className="habit-note">”Väntat” räknas på minuten, ställningen och hur bra lagen är. Efter bytet räknas även skotten tidigare i matchen, så att ett lag inte ser bättre ut bara för att det värsta trycket ändå hade gått över. Vi kan inte bevisa att det är själva bytet som gör skillnaden.</p>
      <p className="habit-note">Räknat den 26 december 2026 på 1&nbsp;140 tillfällen då ett lag för första gången bytte minst två spelare samtidigt, från paus till minut 75, i 866 matcher utan rött kort i sju ligor. Byten på grund av skada räknas inte. Vi har inte sparat Unibets liveodds.</p>
    </>
  );
}

/** How matches end and who scores next from the score at a minute, all teams together. */
export function Leads({ minute, onMinute, question, onQuestion }: { minute: LeadMinute; onMinute: (value: LeadMinute) => void; question: Question; onQuestion: (value: Question) => void }) {
  const choices = (
    <>
      <ChoiceOrList label="Vad du vill veta" value={question} onChange={onQuestion} options={QUESTIONS} />
      {!NO_MINUTE.includes(question) && <Choice label={question === 'left' ? 'Kvar vid' : 'Ställningen vid'} value={minute} onChange={onMinute} options={MINUTES} />}
    </>
  );
  if (question === 'left') return <>{choices}<WhatIsLeft minute={minute} /></>;
  if (question === 'half') return <>{choices}<HalfCarryTable /></>;
  if (question === 'change') return <>{choices}<AfterChange /></>;
  if (question === 'spell') return <>{choices}<AfterSpell /></>;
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
        : 'Ett starkt lag gör nästa mål oftare och ett svagt mer sällan. Vi har provat att räkna fram chansen för en viss match, men den klarade inte vårt test och visas därför inte.'} Räknat den 26 december 2026 på 1&nbsp;486 matcher i sju ligor. Championship och Eredivisie är inte med.</p>
    </>
  );
}
