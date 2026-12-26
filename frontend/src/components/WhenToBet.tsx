import { Link } from 'react-router-dom';
import { ODDS_DRIFT, type Way } from '../domain/when-to-bet';

const GROUPS: { way: Way; title: string; text: string }[] = [
  { way: 'down', title: 'Oddset brukar sjunka', text: 'Tror du på över får du i snitt bättre odds om du spelar tidigt.' },
  { way: 'up', title: 'Oddset brukar stiga', text: 'Tror du på över kan du vänta. Tror du på under är det bättre att spela tidigt.' },
  { way: 'none', title: 'Ingen tydlig riktning', text: 'I snitt spelar det ingen större roll när du spelar.' },
];
const percent = (value: number) => `${value.toLocaleString('sv-SE', { minimumFractionDigits: 1, signDisplay: 'exceptZero' })}\u00a0%`;

/** Whether the odds usually get better or worse during the last three days. */
export function WhenToBet() {
  return (
    <>
      <p className="habit-note">Unibets odds tre dygn före avspark mot samma spel några timmar före. Siffrorna i staplarna är antal av 100 matcher.</p>
      <div className="odds-drift">
        <p className="odds-drift__legend"><span><i className="is-down" />Sjönk minst 5&nbsp;%</span><span><i className="is-same" />Ungefär samma</span><span><i className="is-up" />Steg minst 5&nbsp;%</span></p>
        {GROUPS.map((group) => (
          <section key={group.way} aria-labelledby={`drift-${group.way}`}>
            <h2 id={`drift-${group.way}`}>{group.title}</h2>
            <p>{group.text}</p>
            <ul>
              {ODDS_DRIFT.filter((row) => row.way === group.way).map((row) => {
                const same = 100 - row.down - row.up;
                return (
                  <li key={row.bet}>
                    <strong>{row.bet}</strong>
                    <span className="odds-drift__change">{percent(row.change)} <small>i snitt</small></span>
                    <span className="odds-drift__bar" role="img" aria-label={`Av 100 matcher sjönk oddset i ${row.down}, låg ungefär still i ${same} och steg i ${row.up}.`}>
                      <i className="is-down" style={{ flexGrow: row.down }}>{row.down}</i>
                      <i className="is-same" style={{ flexGrow: same }}>{same}</i>
                      <i className="is-up" style={{ flexGrow: row.up }}>{row.up}</i>
                    </span>
                  </li>
                );
              })}
            </ul>
          </section>
        ))}
        <section aria-labelledby="drift-on">
          <h2 id="drift-on">Fortsätter en rörelse?</h2>
          <p><strong>På vem som vinner: ja, lite.</strong> Har hemmalagets chans stigit med tre procentenheter fram till ett och ett halvt dygn före avspark brukar den stiga med ungefär en till. Samma sak när den sjunkit.</p>
          <p><strong>På hörnor: nej, snarare tvärtom.</strong> En liten del av rörelsen brukar gå tillbaka.</p>
        </section>
      </div>
      <p className="habit-note"><strong>Rätt tidpunkt räcker inte för att gå med vinst.</strong> Skillnaden är en eller ett par procent, och <Link to="/statistik?visa=avgift">Unibets avgift</Link> är större: 5,5&nbsp;% på mål och 8&nbsp;% på hörnor. På skott på mål går avgiften inte att räkna ut, för där säljs bara över.</p>
      <p className="habit-note">Bygger på 399 matcher i sju ligor sedan slutet av juli. Vi följer samma linje hela vägen. Vi har inga sparade odds mellan 30 och 6 timmar före avspark. Antal skott är inte med, för där har vi för få matcher.</p>
    </>
  );
}
