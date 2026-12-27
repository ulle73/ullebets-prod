import { PageHeader } from '../components/PageHeader';
import { StateNotice } from '../components/StateNotice';
import { useSystemStatus } from '../data/queries';
import { when } from '../domain/count-bets';
import { groupRuns, levelOf, type StatusGroup, type StatusRow } from '../domain/system-status';

const STATUS_NAMES: Record<string, string> = {
  succeeded: 'Klart', success: 'Klart', ok: 'OK', healthy: 'OK', verified: 'OK', partial: 'Delvis', warn: 'Varning', warning: 'Varning',
  failed: 'Gick fel', failure: 'Gick fel', blocked: 'Stoppat', unproven: 'Obevisat', running: 'Pågår', unknown: 'Okänt',
};

function Groups({ title, detail, rows, empty }: { title: string; detail: string; rows: StatusRow[]; empty: string }) {
  const groups = groupRuns(rows);
  return (
    <section className="old-model">
      <h2>{title}</h2>
      <p>{groups.length ? detail : empty}</p>
      {groups.length > 0 && <ul className="status-list">{groups.map((group) => <Group group={group} key={group.key} />)}</ul>}
    </section>
  );
}

function Group({ group }: { group: StatusGroup }) {
  const level = levelOf(group.status);
  return (
    <li>
      <span className={`status-list__state is-${level}`}>{STATUS_NAMES[group.status] ?? group.status}</span>
      <div>
        <strong>{group.name}</strong>
        {level !== 'good' && group.message && <span>{group.message}</span>}
        <small>{[group.name === group.key ? null : group.key, group.runs > 1 ? `${group.runs} körningar${group.failed ? `, ${group.failed} gick fel` : ''}` : null].filter(Boolean).join(' · ')}</small>
      </div>
      <time dateTime={group.at}>{Number.isNaN(Date.parse(group.at)) ? '—' : when(group.at)}</time>
    </li>
  );
}

export function SystemStatusPage() {
  const query = useSystemStatus();
  if (query.isLoading) return <StateNotice state="loading" title="Hämtar systemstatus" detail="De senaste jobben och kontrollerna." />;
  if (query.isError || !query.data) return <StateNotice state="failed" title="Systemstatus kunde inte hämtas" detail="Försök igen om en stund." />;

  const { jobs, health, audits } = query.data;
  const groups = [jobs, health, audits].flatMap((rows) => groupRuns(rows));
  const levels = groups.map((group) => levelOf(group.status));
  const earlier = groups.some((group) => group.failed > 0);
  const bad = levels.filter((level) => level === 'bad').length;
  const warnings = levels.filter((level) => level === 'warn').length;
  const verdict = !levels.length ? 'Inget har körts än' : bad ? `${bad} ${bad === 1 ? 'sak' : 'saker'} gick fel` : earlier ? 'Allt fungerar nu, men något gick fel tidigare' : 'Inget har gått fel';
  return (
    <div className="page-stack">
      <PageHeader eyebrow="Drift" title="Systemstatus" subtitle="Går hämtningen och rättningen som den ska? Bara det senaste läget för varje jobb visas." />
      <p className={`status-verdict is-${bad ? 'bad' : 'good'}`}><strong>{verdict}</strong>{warnings > 0 && <span>{warnings} {warnings === 1 ? 'varning' : 'varningar'}, till exempel för att data saknas i källan</span>}</p>
      <Groups title="Senaste jobb" detail="Det som hämtar, räknar och rättar." rows={jobs} empty="Inga jobb har körts än." />
      <Groups title="Kontroller av data" detail="Körs efter varje jobb och ser efter om något saknas." rows={health} empty="Inga kontroller har körts än." />
      <Groups title="Granskningar" detail="Jämför det som sparats med källan." rows={audits} empty="Inga granskningar har körts än." />
    </div>
  );
}
