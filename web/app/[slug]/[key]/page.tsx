import Link from 'next/link';
import { notFound } from 'next/navigation';

import { PageHeader } from '@/components/shell/page-header';
import { NewTaskButton } from '@/components/tasks/task-dialog';
import { TaskTable } from '@/components/tasks/task-table';
import { buttonVariants } from '@/components/ui/button';
import { read } from '@/lib/server-api';
import { requireMembership } from '@/lib/session';
import type { Member, Task, Workflow, Workspace } from '@/lib/types';

type Params = Promise<{ slug: string; key: string }>;

export default async function WorkspacePage({ params }: { params: Params }) {
  const { slug, key } = await params;
  await requireMembership(slug);

  const workspace = await read<Workspace>(`/orgs/${slug}/workspaces/${key}`);
  if (!workspace) notFound();

  const [workflow, tasks, members] = await Promise.all([
    read<Workflow>(`/orgs/${slug}/workspaces/${key}/workflow`),
    read<Task[]>(`/orgs/${slug}/workspaces/${key}/tasks`),
    read<Member[]>(`/orgs/${slug}/members`),
  ]);
  if (!workflow || !tasks || !members) throw new Error(`Could not load ${key}`);

  const open = tasks.filter((task) => !task.is_complete).length;

  return (
    <>
      <PageHeader
        title={workspace.name}
        meta={`${open} open of ${tasks.length}`}
        actions={
          <>
            <Link
              href={`/${slug}/${workspace.key}/workflow`}
              className={buttonVariants({ variant: 'outline', size: 'sm' })}
            >
              Workflow
            </Link>
            <NewTaskButton slug={slug} workspace={workspace.key} members={members} />
          </>
        }
      />

      <TaskTable
        slug={slug}
        workspace={workspace.key}
        tasks={tasks}
        states={workflow.states}
        members={members}
        today={new Date().toISOString().slice(0, 10)}
      />
    </>
  );
}
