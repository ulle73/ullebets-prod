import { modelOptions, type CountModel } from '../domain/count-bets';
import { Choice } from './Choice';

export function ModelChoice({ value, onChange }: { value: CountModel; onChange: (value: CountModel) => void }) {
  return <Choice<CountModel> label="Modell" value={value} onChange={onChange} options={modelOptions} />;
}
