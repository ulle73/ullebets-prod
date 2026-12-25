import { useSearchParams } from 'react-router-dom';
import type { CountModel } from '../domain/count-bets';

/** The chosen model lives in the address, so a link opens the same view. No choice means 218. */
export function useModelChoice(): [CountModel, (value: CountModel) => void] {
  const [params, setParams] = useSearchParams();
  const change = (value: CountModel) => {
    const next = new URLSearchParams(params);
    if (value === 'count_model_v1') next.set('modell', 'dagens');
    else next.delete('modell');
    setParams(next, { replace: true });
  };
  return [params.get('modell') === 'dagens' ? 'count_model_v1' : 'average_218', change];
}
