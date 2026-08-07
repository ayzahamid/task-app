import Link from 'next/link';
import { notFound } from 'next/navigation';

import { PageHeader } from '@/components/shell/page-header';
import { buttonVariants } from '@/components/ui/button';
import { WorkflowEditor } from '@/components/workspace/workflow-editor';
import { read } from '@/lib/server-api';
import { requireMembership } from '@/lib/session';
import type { Workflow, Workspace } from '@/lib/types';

type Params = Promise<{ slug: string; key: string }>;

export default async function WorkflowPage({ params }: { params: Params }) {
  const { slug, key } = await params;
  const { membership } = await requireMembership(slug);

  const workspace = await read<Workspace>(`/orgs/${slug}/workspaces/${key}`);
  if (!workspace) notFound();

  const workflow = await read<Workflow>(`/orgs/${slug}/workspaces/${key}/workflow`);
  if (!workflow) throw new Error(`Could not load the workflow for ${key}`);

  return (
    <>
      <PageHeader
        title={`${workspace.name} workflow`}
        meta={`${workflow.states.length} states, ${workflow.transitions.length} legal moves`}
        actions={
          <Link
            href={`/${slug}/${workspace.key}`}
            className={buttonVariants({ variant: 'outline', size: 'sm' })}
          >
            Back to tasks
          </Link>
        }
      />

      <div className="min-h-0 flex-1 overflow-y-auto">
        <WorkflowEditor
          slug={slug}
          workspace={workspace.key}
          workflow={workflow}
          canManage={membership.role === 'owner' || membership.role === 'admin'}
        />
      </div>
    </>
  );
}
