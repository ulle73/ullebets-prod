import { Star } from 'lucide-react';
import { toggleTeam, useMyTeams } from '../data/my-teams';

export function FollowTeam({ teamKey }: { teamKey: string }) {
  const follows = useMyTeams().includes(teamKey);
  return (
    <button type="button" className={`follow-team${follows ? ' is-active' : ''}`} aria-pressed={follows} onClick={() => toggleTeam(teamKey)}>
      <Star size={16} aria-hidden="true" fill={follows ? 'currentColor' : 'none'} />{follows ? 'Du följer laget' : 'Följ laget'}
    </button>
  );
}
