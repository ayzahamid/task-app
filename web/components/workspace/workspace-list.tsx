'use client';

import Link from 'next/link';
import { useActionState, useEffect, useRef } from 'react';

import { createWorkspace } from '@/app/[slug]/actions';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { idle } from '@/lib/form';
import type { Workspace } from '@/lib/types';

function NewWorkspace({ slug }: { slug: string }) {
  const [state, dispatch] = useActionState(createWorkspace, idle);
  const form = useRef<HTMLFormElement>(null);

  useEffect(() => {
    if (!state.error) form.current?.reset();
  }, [state]);

  return (
    <form ref={form} action={dispatch} className="flex flex-wrap items-center gap-1.5">
      <input type="hidden" name="slug" value={slug} />
      <Input name="name" placeholder="Engineering" className="h-7 w-44" required />
      <Input
        name="key"
        placeholder="ENG"
        className="tabular h-7 w-16 uppercase"
        maxLength={5}
        aria-label="Key, left blank to take it from the name"
      />
      <Button size="sm" type="submit">
        Add
      </Button>
      {state.error ? <span className="text-destructive">{state.error}</span> : null}
    </form>
  );
}

type Props = {
  slug: string;
  workspaces: Workspace[];
  canManage: boolean;
};

export function WorkspaceList({ slug, workspaces, canManage }: Props) {
  return (
    <section className="rounded-lg border bg-card">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b px-3 py-2">
        <span className="text-xs tracking-widest text-muted-foreground uppercase">
          Workspaces
        </span>
        {canManage ? <NewWorkspace slug={slug} /> : null}
      </div>

      {workspaces.length === 0 ? (
        <p className="px-3 py-4 text-muted-foreground">
          No workspaces yet. A workspace holds tasks and owns its own workflow.
        </p>
      ) : (
        workspaces.map((workspace) => (
          <Link
            key={workspace.id}
            href={`/${slug}/${workspace.key}`}
            className="flex h-row items-center gap-3 border-b px-3 last:border-0 hover:bg-accent"
          >
            <span className="tabular w-14 shrink-0 text-muted-foreground">{workspace.key}</span>
            <span className="min-w-0 flex-1 truncate">{workspace.name}</span>
            {workspace.description ? (
              <span className="hidden truncate text-muted-foreground sm:block">
                {workspace.description}
              </span>
            ) : null}
          </Link>
        ))
      )}
    </section>
  );
}
