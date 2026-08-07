import Link from 'next/link';
import { notFound } from 'next/navigation';

import { WorkflowView } from '@/components/workspace/workflow-view';
import { Badge } from '@/components/ui/badge';
import { read } from '@/lib/server-api';
import { requireMembership } from '@/lib/session';
import type { Workflow, Workspace } from '@/lib/types';

type Params = Promise<{ slug: string; key: string }>;

export default async function WorkspacePage({ params }: { params: Params }) {
  const { slug, key } = await params;
  const { membership } = await requireMembership(slug);

  const workspace = await read<Workspace>(`/orgs/${slug}/workspaces/${key}`);
  if (!workspace) notFound();

  const workflow = await read<Workflow>(`/orgs/${slug}/workspaces/${key}/workflow`);
  if (!workflow) throw new Error(`Could not load the workflow for ${key}`);

  return (
    <main className="mx-auto max-w-3xl px-6 py-16">
      <nav className="mb-6 flex items-center gap-2 text-muted-foreground">
        <Link href={`/${slug}`} className="hover:text-foreground">
          {membership.org.name}
        </Link>
        <span>/</span>
        <span className="tabular text-foreground">{workspace.key}</span>
      </nav>

      <header className="mb-8">
        <h1 className="flex items-center gap-2 text-xl font-medium tracking-tight">
          {workspace.name}
          <Badge variant="secondary" className="tabular">
            {workspace.key}
          </Badge>
        </h1>
        {workspace.description ? (
          <p className="mt-1 text-muted-foreground">{workspace.description}</p>
        ) : null}
      </header>

      <WorkflowView workflow={workflow} />

      <p className="mt-8 text-muted-foreground">
        Tasks come next. They will take their key from this workspace, so the first one here
        is {workspace.key}-1.
      </p>
    </main>
  );
}
