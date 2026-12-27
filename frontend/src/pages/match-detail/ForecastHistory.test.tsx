import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import type { ForecastPoint } from '../../domain/types';
import { ForecastHistory } from './ForecastHistory';

it('keeps price, EV, outcome and official CLV together for one model, period, side and line', async () => {
  const user = userEvent.setup();
  const first: ForecastPoint = {
    modelId: 'adaptive:079', modelLabel: 'Skott', statKey: 'shotsOnGoal', scope: 'away',
    line: 3.5, period: 'ALL', direction: 'over', checkpoint: 'T_MINUS_2H',
    capturedAt: '2026-12-21T02:31:48Z', predictedAt: '2026-12-21T02:33:01Z',
    ev: 0.012, probability: 0.562, odds: 1.8, clvPct: 0, closingOdds: 1.8, result: 'loss', actual: 0,
  };
  const points: ForecastPoint[] = [
    first,
    { ...first, checkpoint: 'T_MINUS_10M', capturedAt: '2026-12-21T07:50:00Z', predictedAt: '2026-12-21T07:50:30Z', clvPct: null, closingOdds: null },
    { ...first, line: 4.5, odds: 2.3 },
    { ...first, direction: 'under', odds: 1.2 },
    { ...first, period: '1ST', odds: 1.55 },
    { ...first, modelId: 'ml:v6', modelLabel: 'V6', odds: 1.6, ev: -0.07, clvPct: 3.8, result: null, actual: null },
  ];
  const { rerender } = render(<ForecastHistory points={points} period="ALL" />);
  await user.selectOptions(screen.getByLabelText('Spel'), 'Skott på mål · Bortalaget · över 3,5');
  const table = within(screen.getByRole('table'));
  expect(table.getAllByRole('row')).toHaveLength(3);
  expect(table.getByText('2 timmar före')).toBeInTheDocument();
  expect(table.getByText(/03:31/)).toBeInTheDocument();
  expect(table.getAllByText('+1,2 %')).toHaveLength(2);
  expect(table.getByText('0,0 %')).toBeInTheDocument();
  expect(table.getByText('Sista')).toBeInTheDocument();
  expect(table.getAllByText('Det blev 0')).toHaveLength(2);
  await user.selectOptions(screen.getByLabelText('Modell'), 'V6');
  expect(table.getByText('−7,0 %')).toBeInTheDocument();
  expect(table.getByText('+3,8 %')).toBeInTheDocument();
  expect(table.getByText('Väntar')).toBeInTheDocument();
  rerender(<ForecastHistory points={points} period="1ST" />);
  expect(screen.getByLabelText('Modell')).toHaveValue('ml:v6');
  expect(screen.queryByRole('table')).not.toBeInTheDocument();
  await user.selectOptions(screen.getByLabelText('Modell'), 'Skott');
  expect(screen.getByText('1,55')).toBeInTheDocument();
  rerender(<ForecastHistory points={points} period="2ND" />);
  expect(screen.queryByRole('table')).not.toBeInTheDocument();
});
