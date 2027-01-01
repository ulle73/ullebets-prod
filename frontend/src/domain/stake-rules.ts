/** How much is staked on each bet. The figures are from our tests 279, 326 and 388, on 605 old bets in months that went unusually well. The rules are in ev_model/stake_rules.py. */
export const stakeRules = {
  value: {
    name: 'Efter värde', label: 'Efter värde (gav mest i testet)',
    how: '1 enhet för varje 10 % som modellen säger att spelet är värt, högst 3 enheter.',
    test: 'Gav mest per satsad krona i vårt test på 605 gamla spel: +29,0 %, mot +19,6 % med lika stor insats. Det var ovanligt bra månader, och att regeln håller framåt är inte bevisat.',
  },
  eighthKelly: {
    name: 'Åttondels Kelly', label: 'Åttondels Kelly (vår rekommendation)',
    how: 'Mer på spel med högt värde och lågt odds, en åttondel av vad Kellys formel säger. Högst 10 % av kassan per matchdag. Räcker det inte till alla går de sämsta spelen bort först.',
    test: 'Den vi rekommenderar när det gäller en hel kassa. I testet halverades kassan i 2 till 3 fall av 100, om tre fjärdedelar av värdet var sant. Har bolaget rätt och vi fel halveras den i 89 av 100.',
  },
  quarterKelly: {
    name: 'Fjärdedels Kelly', label: 'Fjärdedels Kelly',
    how: 'En fjärdedel av vad Kellys formel säger, högst 10 % av kassan per matchdag.',
    test: 'Växte lite mer än en åttondel i testet, men kassan halverades i 6 fall av 100.',
  },
  fullKelly: {
    name: 'Full Kelly', label: 'Full Kelly',
    how: 'Hela insatsen som Kellys formel säger, högst 20 % av kassan per matchdag.',
    test: 'För riskabel: kassan halverades i 47 fall av 100, även när det mesta av värdet var sant.',
  },
  percent: {
    name: '1 % av kassan', label: '1 % av kassan',
    how: 'Lika stor del av kassan på varje spel, högst 10 % av kassan per matchdag.',
    test: 'Trygg: kassan halverades i 1 fall av 100. Den växte mindre än med en åttondels Kelly.',
  },
  sameWin: {
    name: 'Samma vinst', label: 'Samma vinst på varje spel',
    how: 'Insatsen väljs så att varje vinst ger 1 enhet. Det blir mer på låga odds och mindre på höga.',
    test: 'Sämre än lika stor insats i testet: +14,0 % mot +19,6 % per satsad krona.',
  },
  martingale: {
    name: 'Dubbla efter förlust', label: 'Dubbla efter förlust (underkänd)',
    how: '1 enhet på varje spel. Efter en matchdag som gick minus dubblas insatsen, och efter en som inte gjorde det börjar den om.',
    test: 'Underkänd: kassan tog slut i 65 fall av 100, även när det mesta av värdet var sant.',
  },
} as const;

export type StakeRule = keyof typeof stakeRules;
/** flat is a choice only for the model that stakes by value itself. */
export type StakeChoice = StakeRule | 'flat';
export const isStakeChoice = (value: string | null): value is StakeChoice => value === 'flat' || (value !== null && value in stakeRules);
export const stakeName = (rule: StakeChoice) => (rule === 'flat' ? '1 enhet på varje' : stakeRules[rule].name);

/** What a rule did to a bank of 100 units. fall: the deepest fall from the top, and flatFall the same with one unit on every bet. unstaked: graded bets that got nothing. broke: when the bank could not cover a day. */
export interface Staking { rule: StakeChoice; start: number; bank: number; staked: number; fall: number; flatFall: number; unstaked: number; broke: string | null }

/** The choices of the filter. The model that stakes by value itself starts with that. */
export function stakeOptions(ownByValue: boolean): { value: string; text: string }[] {
  const rules = Object.entries(stakeRules).map(([value, { label }]) => ({ value, text: label }));
  return ownByValue ? [{ value: '', text: 'Efter värde (modellens egen)' }, { value: 'flat', text: '1 enhet på varje' }, ...rules.filter(({ value }) => value !== 'value')] : [{ value: '', text: '1 enhet på varje' }, ...rules];
}
