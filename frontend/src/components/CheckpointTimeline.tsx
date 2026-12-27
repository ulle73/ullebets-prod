import { Check, TriangleAlert } from 'lucide-react';
import { when } from '../domain/count-bets';
import type { CheckpointReadModel } from '../domain/types';

function leadTime({ minutesToKickoff, label }: CheckpointReadModel) {
  if (minutesToKickoff == null) return label;
  const minutes = Math.round(minutesToKickoff);
  if (minutes < 0) return `${-minutes} min efter avspark`;
  const hours = Math.round(minutes / 60);
  const days = Math.round(minutes / 1440);
  return minutes < 90 ? `${minutes} min före` : hours < 24 ? `${hours} timmar före` : `${days} ${days === 1 ? 'dag' : 'dagar'} före`;
}

export function CheckpointTimeline({ checkpoints }: { checkpoints: CheckpointReadModel[] }) {
  return (
    <ol className="checkpoint-timeline" aria-label="När oddsen hämtades">
      {checkpoints.map((checkpoint) => {
        const Icon = checkpoint.invalidForModel ? TriangleAlert : Check;
        return (
          <li key={`${checkpoint.label}:${checkpoint.capturedAt ?? ''}`} className={`checkpoint checkpoint--${checkpoint.invalidForModel ? 'missing' : 'captured'}`}>
            <span className="checkpoint__icon"><Icon size={15} aria-hidden="true" /></span>
            <strong>{leadTime(checkpoint)}</strong>
            <span>{checkpoint.capturedAt ? when(checkpoint.capturedAt) : 'Tid saknas'}{checkpoint.invalidForModel && ', används inte'}</span>
          </li>
        );
      })}
    </ol>
  );
}
