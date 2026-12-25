import { useSearchParams } from 'react-router-dom';
import type { CountModel } from '../domain/count-bets';

/** The chosen model lives in the address, so a link opens the same view. */
export function useModelChoice(): [CountModel, (value: CountModel) => void] {
  const [params, setParams] = useSearchParams();
  const change = (value: CountModel) => {
    const next = new URLSearchParams(params);
    if (value === 'average_218') next.set('modell', '218');
    else next.delete('modell');
    setParams(next, { replace: true });
  };
  return [params.get('modell') === '218' ? 'average_218' : 'count_model_v1', change];
}
