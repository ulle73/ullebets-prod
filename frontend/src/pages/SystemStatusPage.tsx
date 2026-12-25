import { ClipboardCheck, RadioTower, ShieldCheck } from 'lucide-react';
import { MetricTile } from '../components/MetricTile';
import { PageHeader } from '../components/PageHeader';
import { StateNotice } from '../components/StateNotice';
import { useSystemStatus } from '../data/queries';
import { when } from '../domain/count-bets';

function primitive(row: Record<string, unknown>, key: string): string | null {
  const value = row[key];
  return typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean' ? String(value) : null;
}

function firstText(row: Record<string, unknown>, keys: string[], fallback = '—'): string {
  for (const key of keys) {
    const value = primitive(row, key);
    if (value) return value;
  }
  return fallback;
}

function statusClass(status: string): string {
  const normalized = status.toLocaleLowerCase('sv-SE');
  if (['verified', 'success', 'succeeded', 'ok', 'healthy'].includes(normalized)) return 'status-badge status-badge--verified';
  if (['partial', 'warn', 'warning'].includes(normalized)) return 'status-badge status-badge--partial';
  if (['unproven', 'blocked', 'failed', 'failure'].includes(normalized)) return 'status-badge status-badge--unproven';
  return 'status-badge';
}

const STATUS_NAMES: Record<string, string> = {
  succeeded: 'Klart', success: 'Klart', ok: 'OK', healthy: 'OK', verified: 'Verifierat', partial: 'Delvis', warn: 'Varning', warning: 'Varning',
  failed: 'Misslyckades', failure: 'Misslyckades', blocked: 'Stoppat', unproven: 'Obevisat', running: 'Pågår', unknown: 'Okänt',
};

function time(value: string): string {
  return Number.isNaN(Date.parse(value)) ? value : when(value);
}

function StatusBadge({ value }: { value: string }) {
  return <span className={statusClass(value)}>{STATUS_NAMES[value.toLocaleLowerCase('sv-SE')] ?? value}</span>;
}

function OperationsRows({ rows, kind }: { rows: Record<string, unknown>[]; kind: 'jobs' | 'health' | 'audits' }) {
  return (
    <div className="result-table">
      {rows.map((row, index) => {
        const title = kind === 'jobs'
          ? firstText(row, ['job_name', 'name'], 'Jobb')
          : kind === 'health'
            ? firstText(row, ['check_name', 'name', 'report_name', 'job_name'], 'Kontroll')
            : firstText(row, ['audit_name', 'name', 'report_name', 'audit_type'], 'Granskning');
        const status = firstText(row, ['status', 'state'], 'unknown');
        const source = kind === 'jobs'
          ? firstText(row, ['source_workflow', 'workflow', 'match_key'], '')
          : firstText(row, ['message', 'detail', 'reason', 'summary', 'scope_key'], '');
        const started = firstText(row, ['started_at', 'generated_at', 'created_at', 'captured_at']);
        const finished = firstText(row, ['finished_at', 'updated_at', 'generated_at']);
        const key = firstText(row, ['run_id', 'report_id', 'check_id', 'audit_id'], `${kind}:${index}`);
        return (
          <article className="result-row" key={key}>
            <div className="result-row__identity"><strong>{title}</strong>{source && <small>{source}</small>}</div>
            <span><StatusBadge value={status} /></span>
            <span>{time(started)}</span>
            <span>{finished === started ? '' : time(finished)}</span>
            <span>{kind === 'jobs' ? firstText(row, ['duration_seconds', 'attempt'], '') : ''}</span>
          </article>
        );
      })}
    </div>
  );
}

export function SystemStatusPage() {
  const query = useSystemStatus();
  if (query.isLoading) return <StateNotice state="loading" title="Läser systemstatus" detail="Hämtar de senaste jobben och kontrollerna." />;
  if (query.isError || !query.data) return <StateNotice state="failed" title="Systemstatus kunde inte läsas" detail="Försök igen om en stund." />;

  const data = query.data;
  return (
    <div className="page-stack">
      <PageHeader eyebrow="Drift" title="Systemstatus" subtitle="De senaste jobben och kontrollerna, direkt från databasen." />
      <div className="metric-tile-grid metric-tile-grid--3">
        <MetricTile label="Jobb" value={data.jobs.length} detail="Senast lästa" icon={<RadioTower size={14} />} />
        <MetricTile label="Kontroller" value={data.health.length} detail="Senast lästa" tone="brand" icon={<ShieldCheck size={14} />} />
        <MetricTile label="Granskningar" value={data.audits.length} detail="Senast lästa" icon={<ClipboardCheck size={14} />} />
      </div>

      <section className="product-section">
        <div className="section-heading"><div><h2>Senaste jobb</h2></div></div>
        {data.jobs.length ? <OperationsRows rows={data.jobs} kind="jobs" /> : <StateNotice state="empty" title="Inga jobb registrerade" detail="Jobben visas här när de har körts." />}
      </section>
      <section className="product-section">
        <div className="section-heading"><div><h2>Kontroller av data</h2></div></div>
        {data.health.length ? <OperationsRows rows={data.health} kind="health" /> : <StateNotice state="empty" title="Inga kontroller" detail="Kontrollerna visas här när de har körts." />}
      </section>
      <section className="product-section">
        <div className="section-heading"><div><h2>Granskningar</h2></div></div>
        {data.audits.length ? <OperationsRows rows={data.audits} kind="audits" /> : <StateNotice state="empty" title="Inga granskningar" detail="Granskningarna visas här när de har körts." />}
      </section>
    </div>
  );
}
