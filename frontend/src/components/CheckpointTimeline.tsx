import { Check, TriangleAlert } from 'lucide-react';
import type { CheckpointReadModel } from '../domain/types';

function leadTime({ minutesToKickoff, label }: CheckpointReadModel) {
  if (minutesToKickoff == null) return label;
  const minutes = Math.round(minutesToKickoff);
  if (minutes < 0) return `${-minutes} min efter start`;
  const hours = Math.floor(minutes / 60);
  return `${hours ? hours + ' h ' : ''}${minutes % 60} min till start`;
}

export function CheckpointTimeline({ checkpoints }: { checkpoints: CheckpointReadModel[] }) {
  return (
    <ol className="checkpoint-timeline" aria-label="Odds-checkpoints">
      {checkpoints.map((checkpoint) => {
        const Icon = checkpoint.invalidForModel ? TriangleAlert : Check;
        return (
          <li key={`${checkpoint.label}:${checkpoint.capturedAt ?? ''}`} className={`checkpoint checkpoint--${checkpoint.invalidForModel ? 'missing' : 'captured'}`}>
            <span className="checkpoint__icon"><Icon size={15} aria-hidden="true" /></span>
            <strong title={checkpoint.label}>{leadTime(checkpoint)}</strong>
            <span>{checkpoint.capturedAt ? new Date(checkpoint.capturedAt).toLocaleString('sv-SE', { timeZone: 'Europe/Stockholm' }) : 'Tid saknas'}</span>
          </li>
        );
      })}
    </ol>
  );
}
