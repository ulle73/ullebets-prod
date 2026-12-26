import type { CSSProperties } from 'react';
import type { FirstGoalView } from './view-model';

function percentage(value: number | null): string {
  return value === null ? '—' : `${(value * 100).toLocaleString('sv-SE', { maximumFractionDigits: 1 })}%`;
}

function Ring({ label, value, rank, tone }: { label: string; value: number | null; rank: number | null; tone: 'for' | 'against' }) {
  const style = { '--ring-value': `${Math.min(Math.max(value ?? 0, 0), 1) * 360}deg` } as CSSProperties;
  return (
    <div className={`first-goal-ring first-goal-ring--${tone}`}>
      <span>{label}</span>
      <div className="first-goal-ring__visual" style={style}><strong>{percentage(value)}</strong></div>
      <small>{rank === null ? '—' : `#${rank}`}</small>
    </div>
  );
}

function markerLabel(marker: FirstGoalView['markers'][number], homeName: string, awayName: string): string {
  const team = marker.side === 'home' ? homeName : awayName;
  return `${team} ${marker.event === 'scored' ? 'gör först' : 'släpper in först'}`;
}

export function FirstGoalPanel({ view, homeName, awayName }: { view: FirstGoalView; homeName: string; awayName: string }) {
  return (
    <section className="analytics-panel first-goal-panel">
      <header className="analytics-section-title"><h2>Första målet</h2></header>
      <div className="first-goal-layout">
        <div className="first-goal-share">
          <div className="first-goal-team"><strong>{homeName}</strong><div><Ring label="Gör först" value={view.home.scoreFirstPercentage} rank={view.home.scoreFirstRank} tone="for" /><Ring label="Släpper in först" value={view.home.concedeFirstPercentage} rank={view.home.concedeFirstRank} tone="against" /></div></div>
          <div className="first-goal-team first-goal-team--away"><strong>{awayName}</strong><div><Ring label="Gör först" value={view.away.scoreFirstPercentage} rank={view.away.scoreFirstRank} tone="for" /><Ring label="Släpper in först" value={view.away.concedeFirstPercentage} rank={view.away.concedeFirstRank} tone="against" /></div></div>
        </div>
        <div className="first-goal-times" role="group" aria-label="Första målet kommer i snitt, 0 till 90 minuter">
          <p>Minut i snitt</p>
          {view.markers.map((marker) => (
            <div className={`first-goal-time first-goal-time--${marker.side} is-${marker.event}`} key={marker.key}>
              <span>{markerLabel(marker, homeName, awayName)}</span>
              <div aria-hidden="true">{marker.position !== null && <i style={{ left: `${marker.position * 100}%` }} />}</div>
              <strong>{marker.minute === null ? '—' : `${marker.minute.toLocaleString('sv-SE', { maximumFractionDigits: 1 })}'`}</strong>
            </div>
          ))}
          <div className="first-goal-times__scale" aria-hidden="true">{[0, 30, 60, 90].map((minute) => <span key={minute}>{minute}</span>)}</div>
        </div>
      </div>
    </section>
  );
}
