import { SocketProbe } from '@/components/socket-probe';
import { StatusDot, type Health } from '@/components/status-dot';
import { fetchFromApi } from '@/lib/api';

type HealthResponse = { ok: boolean; database: string; redis: string };

async function readHealth(): Promise<HealthResponse | null> {
  try {
    return await fetchFromApi<HealthResponse>('/health');
  } catch {
    return null;
  }
}

function Row({ label, state, value }: { label: string; state: Health; value: string }) {
  return (
    <div className="flex items-center justify-between border-b border-line px-3 h-row">
      <span className="flex items-center gap-2">
        <StatusDot state={state} />
        {label}
      </span>
      <span className="tabular text-muted">{value}</span>
    </div>
  );
}

export default async function Page() {
  const health = await readHealth();
  const reached: Health = health ? 'up' : 'down';

  return (
    <main className="mx-auto max-w-lg px-6 py-20">
      <header className="mb-8 flex items-baseline justify-between">
        <h1 className="text-sm font-medium tracking-tight">Task app</h1>
        <span className="tabular text-xs text-faint">v0.1.0</span>
      </header>

      <p className="mb-6 text-muted">
        Nothing is built yet. This page only confirms the pieces are talking to each other.
      </p>

      <section className="rounded-lg border border-line bg-surface">
        <div className="border-b border-line px-3 py-2 text-xs uppercase tracking-widest text-faint">
          Setup check
        </div>

        <Row
          label="http api"
          state={reached}
          value={health ? 'reachable' : 'unreachable'}
        />
        <Row
          label="postgres"
          state={health?.database === 'up' ? 'up' : 'down'}
          value={health?.database ?? 'unknown'}
        />
        <Row
          label="redis"
          state={health?.redis === 'up' ? 'up' : 'down'}
          value={health?.redis ?? 'unknown'}
        />
        <SocketProbe />
      </section>

      <p className="mt-6 text-xs text-faint">
        API reference at{' '}
        <a className="text-muted underline underline-offset-2 hover:text-text" href="/api/docs">
          /api/docs
        </a>
      </p>
    </main>
  );
}
