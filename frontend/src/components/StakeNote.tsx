import { odds, units, when } from '../domain/count-bets';
import { stakeName, stakeRules, type StakeChoice, type Staking } from '../domain/stake-rules';

/** The chosen rule, and what our test of it said. */
export function StakeRuleNote({ rule }: { rule: StakeChoice }) {
  if (rule === 'flat') return null;
  const { name, how, test } = stakeRules[rule];
  return <p className="bets-trained"><strong>{name}.</strong> {how} {test} Insatsen gör aldrig ett dåligt spel bra.</p>;
}

/** What the rule did to the bank, on the bets the page counts. */
export function StakeResult({ staking }: { staking: Staking }) {
  const { rule, start, bank, staked, fall, flatFall, unstaked, broke } = staking;
  return (
    <p className="bets-trained">
      {`Insats: ${stakeName(rule)}. ${staked > 0 ? `${odds(staked)} enheter är satsade på rättade spel, och en kassa på ${start} enheter har blivit ${odds(bank)}. Läst efter varje matchdag var det största fallet ${odds(fall)} enheter${rule === 'flat' ? '' : `, mot ${odds(flatFall)} med 1 enhet på varje`}.` : 'Inget spel med insats är rättat än.'}`}
      {broke ? ` Den ${when(broke)} räckte kassan inte till dagens alla spel, och då är det slut.` : unstaked > 0 && ` ${unstaked} av de rättade spelen fick ingen insats, för pengarna för den matchdagen var slut.`}
    </p>
  );
}

/** The stake of one bet, in the row of figures. */
export const StakeCell = ({ stake }: { stake?: number | undefined }) => (stake === undefined ? null : <div><dt>Insats</dt><dd>{stake < 0.005 ? 'Ingen' : units(stake).replace('+', '')}</dd></div>);
