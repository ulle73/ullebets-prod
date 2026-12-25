import { modelNames, type CountModel } from '../domain/count-bets';
import { Choice } from './Choice';

export function ModelChoice({ value, onChange }: { value: CountModel; onChange: (value: CountModel) => void }) {
  return <Choice<CountModel> label="Modell" value={value} onChange={onChange} options={[['count_model_v1', modelNames.count_model_v1], ['average_218', modelNames.average_218]]} />;
}
