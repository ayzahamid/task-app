'use client';

import { Check, Trash2 } from 'lucide-react';
import { useActionState, useEffect, useRef } from 'react';

import { addState, removeState, setMove, updateState } from '@/app/[slug]/actions';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Band } from '@/components/shell/page-header';
import { idle } from '@/lib/form';
import { useDraft, useSubmitOnChange } from '@/lib/submit-on-change';
import type { StateKind, Workflow, WorkflowState } from '@/lib/types';
import { cn } from '@/lib/utils';

const KINDS: { value: StateKind; label: string; hint: string }[] = [
  { value: 'backlog', label: 'Not started', hint: 'Waiting to be picked up' },
  { value: 'active', label: 'In progress', hint: 'Somebody is on it' },
  { value: 'blocked', label: 'Blocked', hint: 'Waiting on something else' },
  { value: 'done', label: 'Done', hint: 'Finished, counts towards progress' },
  { value: 'cancelled', label: 'Cancelled', hint: 'Abandoned, closed but not finished' },
];

const SWATCHES = [
  '#8b98a9',
  '#2f6df5',
  '#7c5cff',
  '#b0700c',
  '#12925a',
  '#cf3b41',
  '#0f9b9b',
  '#98a3b3',
];

type Scope = { slug: string; workspace: string };

const STATE_COLUMNS = 'grid-cols-[20px_minmax(0,1fr)_150px_minmax(0,1.4fr)_44px]';

function hidden(scope: Scope) {
  return (
    <>
      <input type="hidden" name="slug" value={scope.slug} />
      <input type="hidden" name="workspace" value={scope.workspace} />
    </>
  );
}

function StateRow({ scope, state }: { scope: Scope; state: WorkflowState }) {
  const [saved, save] = useActionState(updateState, idle);
  const [removed, remove] = useActionState(removeState, idle);

  const name = useDraft(state.name);
  const kind = useSubmitOnChange(state.kind);
  const colour = useSubmitOnChange(state.color, () => kind.form.current?.requestSubmit());
  const form = kind.form;

  return (
    <div className="border-b">
      <div
        className={cn('grid h-11 items-center gap-3 px-4 hover:bg-background', STATE_COLUMNS)}
      >
        <form ref={form} action={save} className="contents">
          {hidden(scope)}
          <input type="hidden" name="state" value={state.id} />

          <label className="relative size-5 cursor-pointer justify-self-start">
            <span
              className="block size-5 rounded-full border"
              style={{ background: colour.choice }}
            />
            <select
              name="color"
              value={colour.choice}
              onChange={(event) => colour.setChoice(event.target.value)}
              aria-label={`Colour for ${state.name}`}
              className="absolute inset-0 cursor-pointer opacity-0"
            >
              {SWATCHES.map((swatch) => (
                <option key={swatch} value={swatch}>
                  {swatch}
                </option>
              ))}
            </select>
          </label>

          <Input
            name="name"
            value={name.value}
            onChange={(event) => name.setValue(event.target.value)}
            onBlur={() => {
              if (name.changed) form.current?.requestSubmit();
            }}
            aria-label={`Name of ${state.name}`}
            className="h-7 border-transparent bg-transparent shadow-none hover:border-input focus:border-input"
          />

          <Select
            items={KINDS.map(({ value, label }) => ({ value, label }))}
            name="kind"
            value={kind.choice}
            onValueChange={(next) => kind.setChoice(next ?? state.kind)}
          >
            <SelectTrigger size="sm" className="h-7 w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {KINDS.map((kind) => (
                <SelectItem key={kind.value} value={kind.value}>
                  {kind.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>

          <span>
            {state.is_initial ? (
              <Badge variant="secondary">tasks start here</Badge>
            ) : (
              <span className="text-muted-foreground">
                {KINDS.find((kind) => kind.value === state.kind)?.hint}
              </span>
            )}
          </span>
        </form>

        <form action={remove} className="text-right">
          {hidden(scope)}
          <input type="hidden" name="state" value={state.id} />
          <Button
            variant="ghost"
            size="icon-xs"
            type="submit"
            aria-label={`Delete ${state.name}`}
            disabled={state.is_initial}
          >
            <Trash2 />
          </Button>
        </form>
      </div>

      {saved.error || removed.error ? (
        <p role="alert" className="px-4 pb-2 text-destructive">
          {saved.error ?? removed.error}
        </p>
      ) : null}
    </div>
  );
}

function AddState({ scope }: { scope: Scope }) {
  const [state, dispatch] = useActionState(addState, idle);
  const form = useRef<HTMLFormElement>(null);

  useEffect(() => {
    if (!state.error) form.current?.reset();
  }, [state]);

  return (
    <form ref={form} action={dispatch} className="flex flex-wrap items-center gap-2 px-4 py-3">
      {hidden(scope)}

      <Input name="name" placeholder="In review" className="h-7 w-44" required />

      <Select
        items={KINDS.map(({ value, label }) => ({ value, label }))}
        name="kind"
        defaultValue="active"
      >
        <SelectTrigger size="sm" className="h-7 w-36">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {KINDS.map((kind) => (
            <SelectItem key={kind.value} value={kind.value}>
              {kind.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>

      <Select
        items={SWATCHES.map((swatch) => ({ value: swatch, label: swatch }))}
        name="color"
        defaultValue={SWATCHES[1]}
      >
        <SelectTrigger size="sm" className="h-7 w-28">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {SWATCHES.map((swatch) => (
            <SelectItem key={swatch} value={swatch}>
              <span className="flex items-center gap-2">
                <span className="size-3 rounded-full border" style={{ background: swatch }} />
                {swatch}
              </span>
            </SelectItem>
          ))}
        </SelectContent>
      </Select>

      <Button size="sm" type="submit">
        Add state
      </Button>

      {state.error ? <span className="text-destructive">{state.error}</span> : null}
    </form>
  );
}

function MoveCell({
  scope,
  from,
  to,
  transitionId,
}: {
  scope: Scope;
  from: WorkflowState;
  to: WorkflowState;
  transitionId?: string;
}) {
  const [, dispatch] = useActionState(setMove, idle);
  const allowed = Boolean(transitionId);

  if (from.id === to.id) {
    return <span className="grid h-8 place-items-center text-muted-foreground/40">.</span>;
  }

  return (
    <form action={dispatch} className="grid h-8 place-items-center">
      {hidden(scope)}
      <input type="hidden" name="from" value={from.id} />
      <input type="hidden" name="to" value={to.id} />
      {transitionId ? <input type="hidden" name="transition" value={transitionId} /> : null}

      <button
        type="submit"
        aria-label={`${allowed ? 'Stop allowing' : 'Allow'} ${from.name} to become ${to.name}`}
        aria-pressed={allowed}
        className={cn(
          'grid size-5 place-items-center rounded-sm border',
          allowed
            ? 'border-transparent bg-foreground text-background'
            : 'border-input hover:bg-accent',
        )}
      >
        {allowed ? <Check className="size-3" /> : null}
      </button>
    </form>
  );
}

export function WorkflowEditor({
  slug,
  workspace,
  workflow,
  canManage,
}: {
  slug: string;
  workspace: string;
  workflow: Workflow;
  canManage: boolean;
}) {
  const scope = { slug, workspace };
  const { states, transitions } = workflow;

  const moveId = new Map(
    transitions.map((move) => [`${move.from_state_id}:${move.to_state_id}`, move.id]),
  );

  return (
    <div>
      <section>
        <Band className={cn('grid', STATE_COLUMNS)} sticky>
          <span />
          <span>Name</span>
          <span>Means</span>
          <span>Notes</span>
          <span className="text-right">Delete</span>
        </Band>

        {states.map((state) => (
          <StateRow key={state.id} scope={scope} state={state} />
        ))}

        {canManage ? (
          <div className="border-b">
            <AddState scope={scope} />
          </div>
        ) : null}
      </section>

      <section>
        <Band>Legal moves</Band>

        <div className="overflow-x-auto px-4 py-3">
          <table className="w-full">
            <thead>
              <tr>
                <th className="w-48 pb-3 text-left text-[11px] font-medium tracking-wider text-muted-foreground uppercase">
                  From
                </th>
                {states.map((state) => (
                  <th key={state.id} className="pb-3 text-center font-normal">
                    <span className="flex flex-col items-center gap-1">
                      <span
                        className="size-1.5 rounded-full"
                        style={{ background: state.color }}
                      />
                      <span className="max-w-20 truncate text-[11px] text-muted-foreground">
                        {state.name}
                      </span>
                    </span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {states.map((from) => (
                <tr key={from.id} className="border-t hover:bg-background">
                  <td className="py-1 pr-3">
                    <span className="flex items-center gap-2">
                      <span
                        className="size-1.5 shrink-0 rounded-full"
                        style={{ background: from.color }}
                      />
                      <span className="truncate">{from.name}</span>
                    </span>
                  </td>
                  {states.map((to) => (
                    <td key={to.id}>
                      <MoveCell
                        scope={scope}
                        from={from}
                        to={to}
                        transitionId={moveId.get(`${from.id}:${to.id}`)}
                      />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <p className="border-t px-4 py-2.5 text-muted-foreground">
          A ticked cell is a move this workflow allows. Anything unticked is refused, so Backlog
          cannot jump straight to Done unless you say it can.
        </p>
      </section>
    </div>
  );
}
