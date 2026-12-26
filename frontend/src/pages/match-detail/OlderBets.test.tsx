import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import type { AutoSelection, ForwardResult } from '../../domain/types';
import { OlderBets } from './OlderBets';

const selection = { selectionKey: 's1', predictionKey: 'p1', statKey: 'cornerKicks', scope: 'away', period: 'ALL', direction: 'under', lineValue: 4.5, selectedOdds: 1.85, predictedWinProbability: 0.555, expectedRoiUnits: 0.026 } as AutoSelection;
const result = { selectionKey: 's1', predictionKey: 'p1', statKey: 'cornerKicks', scope: 'away', period: 'ALL', direction: 'under', lineValue: 4.5, savedOdds: 1.85, settlementResult: null, actualValue: null, officialClv: false, clvPct: null } as ForwardResult;

const rows = (selections: AutoSelection[], results: ForwardResult[]) => {
  const { container, unmount } = render(<OlderBets selections={selections} results={results} homeName="Hull" awayName="Leeds" />);
  const text = screen.queryAllByRole('article').map((row) => row.textContent);
  if (!text.length) expect(container).toBeEmptyDOMElement();
  // Green is for a win. A loss had it too.
  for (const row of screen.queryAllByRole('article')) expect(row.classList.contains('analytics-evidence-row--settled')).toBe(/Vinst/.test(row.textContent));
  unmount();
  return text;
};

it('shows a bet and its result as one row in plain words', () => {
  expect(rows([selection], [result])).toEqual(['Under 4,5 hörnor · LeedsOdds 1,85 · modellens chans 55,5 % · EV +2,6 %Inte avgjort']);
  expect(rows([selection], [{ ...result, settlementResult: 'win', actualValue: 3, officialClv: true, clvPct: 5.5 }])[0]).toMatch(/Vinst, det blev 3CLV \+5,5 %$/);
});

it('keeps a result without its bet, and is hidden when there is nothing', () => {
  expect(rows([], [{ ...result, settlementResult: 'loss', actualValue: 6 }])).toEqual(['Under 4,5 hörnor · LeedsOdds 1,85Förlust, det blev 6']);
  expect(rows([], [])).toEqual([]);
});
