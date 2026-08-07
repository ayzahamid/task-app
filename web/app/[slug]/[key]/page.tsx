import Link from 'next/link';
import { notFound } from 'next/navigation';

import { LiveStatus } from '@/components/shell/live-status';
import { PageHeader } from '@/components/shell/page-header';
import { NewTaskButton } from '@/components/tasks/task-dialog';
import { TaskTable } from '@/components/tasks/task-table';
import { buttonVariants } from '@/components/ui/button';
import { read } from '@/lib/server-api';
import { requireMembership } from '@/lib/session';
import type { Comment, Task, WorkspacePerson, Workflow, Workspace } from '@/lib/types';

type Params = Promise<{ slug: string; key: string }>;
type Query = Promise<{ task?: string }>;

export default async function WorkspacePage({
  params,
  searchParams,
}: {
  params: Params;
  searchParams: Query;
}) {
  const { slug, key } = await params;
  const { task: openKey } = await searchParams;
  const { session, membership } = await requireMembership(slug);

  const workspace = await read<Workspace>(`/orgs/${slug}/workspaces/${key}`);
  if (!workspace) notFound();

  const base = `/orgs/${slug}/workspaces/${key}`;
  const [workflow, tasks, people] = await Promise.all([
    read<Workflow>(`${base}/workflow`),
    read<Task[]>(`${base}/tasks`),
    read<WorkspacePerson[]>(`${base}/members`),
  ]);
  if (!workflow || !tasks || !people) throw new Error(`Could not load ${key}`);

  // Which task is open lives in the URL, so a link in an email opens straight
  // onto it and a refresh brings its comments back with it.
  const comments = openKey
    ? ((await read<Comment[]>(`${base}/tasks/${openKey}/comments`)) ?? [])
    : [];

  const open = tasks.filter((task) => !task.is_complete).length;

  return (
    <>
      <PageHeader
        title={workspace.name}
        meta={`${open} open of ${tasks.length}`}
        actions={
          <>
            <LiveStatus slug={slug} workspace={workspace.key} viewerId={membership.id} />
            <Link
              href={`/${slug}/${workspace.key}/workflow`}
              className={buttonVariants({ variant: 'outline', size: 'sm' })}
            >
              Workflow
            </Link>
            <NewTaskButton
              slug={slug}
              workspace={workspace.key}
              members={people.map((person) => person.member)}
            />
          </>
        }
      />

      <TaskTable
        slug={slug}
        workspace={workspace.key}
        tasks={tasks}
        states={workflow.states}
        people={people}
        openKey={openKey ?? null}
        comments={comments}
        viewer={session.user}
        viewerId={membership.id}
        canModerate={membership.role === 'owner' || membership.role === 'admin'}
        today={new Date().toISOString().slice(0, 10)}
        now={new Date().toISOString()}
      />
    </>
  );
}
