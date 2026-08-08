import { SocketProbe } from '@/components/socket-probe';
import { StatusDot, type Health } from '@/components/status-dot';
import { read } from '@/lib/server-api';

type HealthResponse = { ok: boolean; database: string; redis: string };

/** A dependency reports its own absence, which is not the same as failing. */
function dotFor(value: string | undefined): Health {
  if (value === 'up') return 'up';
  if (value === 'not configured') return 'absent';
  return 'down';
}

function Row({ label, state, value }: { label: string; state: Health; value: string }) {
  return (
    <div className="flex h-row items-center justify-between border-b px-3">
      <span className="flex items-center gap-2">
        <StatusDot state={state} />
        {label}
      </span>
      <span className="tabular text-muted-foreground">{value}</span>
    </div>
  );
}

export default async function StatusPage() {
  const health = await read<HealthResponse>('/health');

  return (
    <main className="h-full overflow-y-auto px-6 py-20">
      <div className="mx-auto max-w-lg">
        <header className="mb-8 flex items-baseline justify-between">
          <h1 className="font-medium">Status</h1>
          <span className="tabular text-muted-foreground">v0.1.0</span>
        </header>

        <section className="rounded-lg border bg-card">
          <div className="border-b px-3 py-2 text-xs tracking-widest text-muted-foreground uppercase">
            Dependencies
          </div>
          <Row
            label="http api"
            state={health ? 'up' : 'down'}
            value={health ? 'reachable' : 'unreachable'}
          />
          <Row
            label="postgres"
            state={dotFor(health?.database)}
            value={health?.database ?? 'unknown'}
          />
          <Row label="redis" state={dotFor(health?.redis)} value={health?.redis ?? 'unknown'} />
          <SocketProbe />
        </section>
      </div>
    </main>
  );
}
