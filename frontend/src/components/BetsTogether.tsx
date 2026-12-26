import { BET_PAIRS, fairTogether, type Together } from '../domain/bets-together';
import { formatOdds } from '../domain/formatters';

const GROUPS: { kind: Together; title: string; text: string }[] = [
  { kind: 'together', title: 'Hör ihop', text: 'Går det ena in gör ofta det andra det också. Oddset för båda ska därför vara lägre än de två oddsen gånger varandra.' },
  { kind: 'against', title: 'Motarbetar varandra', text: 'Går det ena in blir det andra svårare. Oddset för båda ska vara högre än de två oddsen gånger varandra.' },
  { kind: 'apart', title: 'Har inget med varandra att göra', text: 'Oddsen kan gångras rakt av.' },
];

/** Which bets on the same match go in together, for those who combine bets. */
export function BetsTogether() {
  return (
    <>
      <p className="habit-note"><strong>Rättvist ihop:</strong> två spel som vart och ett är rättvist till 2,00 ger 4,00 tillsammans om de inte har med varandra att göra. Siffran visar vad det blir i verkligheten. Ligger spelen långt från 2,00 stämmer den sämre.</p>
      {GROUPS.map((group) => (
        <section className="bets-together" key={group.kind} aria-labelledby={`together-${group.kind}`}>
          <h2 id={`together-${group.kind}`}>{group.title}</h2>
          <p>{group.text}</p>
          <div className="bet-table bet-table--stack">
            <table>
              <thead><tr><th scope="col">Två spel på över</th><th scope="col">Andra går in om första gör det</th><th scope="col">Annars</th><th scope="col">Rättvist odds ihop</th></tr></thead>
              <tbody>
                {BET_PAIRS.filter((pair) => pair.kind === group.kind).map((pair) => (
                  <tr key={`${pair.first} ${pair.second}`}>
                    <th scope="row">{pair.first} <span>och {pair.second}</span></th>
                    <td data-label="Om första går in">{pair.given}&nbsp;%</td>
                    <td data-label="Annars">{pair.otherwise}&nbsp;%</td>
                    <td data-label="Rättvist ihop">{formatOdds(Math.round(fairTogether(pair) * 10) / 10)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ))}
      <p className="habit-note"><strong>Att två spel hör ihop är ingen vinst i sig.</strong> Spelbolagen sänker oddset när du kombinerar. Vi har inte sparat Unibets odds på kombinationer, så vi vet inte om de sänker för mycket eller för lite.</p>
      <p className="habit-note">Gränsen är den som ligger närmast vad vi väntade oss i matchen, så att ett lag är starkt är redan inräknat. Vi prövade 28 par. Sambanden räknades fram på 202 matcher före 15 september och prövades på 893 senare. Par där svaret var osäkert är inte med. Svagast stöd har lagens gula kort ihop, och lagets skott med vinst.</p>
    </>
  );
}
