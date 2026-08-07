import { Badge } from '@/components/ui/badge';
import type { Workflow } from '@/lib/types';

/**
 * The workflow as a set of rules rather than a list of columns.
 *
 * Reading a row left to right gives the whole rule: from this state, these are
 * the only states a task may become. A state with nothing on its right is a
 * dead end, which is worth being able to see at a glance.
 */
export function WorkflowView({ workflow }: { workflow: Workflow }) {
  const byId = new Map(workflow.states.map((state) => [state.id, state]));

  return (
    <section className="rounded-lg border bg-card">
      <div className="border-b px-3 py-2 text-xs tracking-widest text-muted-foreground uppercase">
        Workflow
      </div>

      {workflow.states.map((state) => {
        const targets = workflow.transitions
          .filter((move) => move.from_state_id === state.id)
          .map((move) => byId.get(move.to_state_id))
          .filter((target) => target !== undefined);

        return (
          <div
            key={state.id}
            className="flex min-h-row flex-wrap items-center gap-x-3 gap-y-1 border-b px-3 py-1.5 last:border-0"
          >
            <span className="flex w-40 shrink-0 items-center gap-2">
              <span
                className="size-1.5 shrink-0 rounded-full"
                style={{ background: state.color }}
              />
              <span className="truncate">{state.name}</span>
              {state.is_initial ? <Badge variant="secondary">start</Badge> : null}
            </span>

            <span className="tabular shrink-0 text-muted-foreground">becomes</span>

            {targets.length === 0 ? (
              <span className="text-muted-foreground">nothing, this is a dead end</span>
            ) : (
              <span className="flex flex-wrap items-center gap-1.5">
                {targets.map((target) => (
                  <span
                    key={target.id}
                    className="flex items-center gap-1.5 rounded-md border px-1.5 py-0.5"
                  >
                    <span
                      className="size-1 shrink-0 rounded-full"
                      style={{ background: target.color }}
                    />
                    {target.name}
                  </span>
                ))}
              </span>
            )}
          </div>
        );
      })}

      <p className="px-3 py-2.5 text-muted-foreground">
        These rules are rows in the database, not conditions in the code. A move with no rule
        is refused.
      </p>
    </section>
  );
}
