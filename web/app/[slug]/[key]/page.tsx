import Link from 'next/link';
import { notFound } from 'next/navigation';

import { LiveStatus } from '@/components/shell/live-status';
import { PageHeader } from '@/components/shell/page-header';
import { NewTaskButton } from '@/components/tasks/task-dialog';
import { TaskTable } from '@/components/tasks/task-table';
import { buttonVariants } from '@/components/ui/button';
import { read } from '@/lib/server-api';
import { requireMembership } from '@/lib/session';
import type {
  Comment,
  Page,
  Task,
  TaskPage,
  Workflow,
  Workspace,
  WorkspacePerson,
} from '@/lib/types';

type Params = Promise<{ slug: string; key: string }>;

/** Everything that decides which tasks come back lives here, so a link is the whole view. */
type Query = Promise<{
  task?: string;
  q?: string;
  state?: string;
  assignee?: string;
  priority?: string;
  open?: string;
  show?: string;
}>;

const PER_PAGE = 50;

export default async function WorkspacePage({
  params,
  searchParams,
}: {
  params: Params;
  searchParams: Query;
}) {
  const { slug, key } = await params;
  const query = await searchParams;
  const { session, membership } = await requireMembership(slug);

  const workspace = await read<Workspace>(`/orgs/${slug}/workspaces/${key}`);
  if (!workspace) notFound();

  const base = `/orgs/${slug}/workspaces/${key}`;
  const openKey = query.task;

  // The filters go to the server rather than being applied to whatever arrived,
  // because what arrived is one page. Searching only the loaded page would
  // answer a different question than the one that was asked.
  const asked = new URLSearchParams();
  if (query.q) asked.set('q', query.q);
  if (query.state) asked.set('state_id', query.state);
  if (query.assignee) asked.set('assignee_id', query.assignee);
  if (query.priority) asked.set('priority', query.priority);
  if (query.open === '1') asked.set('open_only', 'true');
  asked.set('limit', String(Number(query.show) || PER_PAGE));

  const [workflow, tasks, people] = await Promise.all([
    read<Workflow>(`${base}/workflow`),
    read<TaskPage>(`${base}/tasks?${asked}`),
    read<WorkspacePerson[]>(`${base}/members`),
  ]);
  if (!workflow || !tasks || !people) throw new Error(`Could not load ${key}`);

  // The open task, its comments and its children all come from the server, so
  // none of them depends on it happening to be on the page that loaded. A link
  // from an email opens a task on page nine just as well as one on page one.
  const [openTask, comments, subtasks] = openKey
    ? await Promise.all([
        read<Task>(`${base}/tasks/${openKey}`),
        read<Page<Comment>>(`${base}/tasks/${openKey}/comments`),
        read<Task[]>(`${base}/tasks/${openKey}/children`),
      ])
    : [null, null, null];

  return (
    <>
      <PageHeader
        title={workspace.name}
        meta={`${tasks.total_tasks} ${tasks.total_tasks === 1 ? 'task' : 'tasks'}`}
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
        tasks={tasks.items}
        page={tasks.page}
        totalTasks={tasks.total_tasks}
        perPage={PER_PAGE}
        states={workflow.states}
        people={people}
        openKey={openKey ?? null}
        openTask={openTask ?? null}
        subtasks={subtasks ?? []}
        comments={comments?.items ?? []}
        olderComments={comments ? comments.page.total - comments.items.length : 0}
        viewer={session.user}
        viewerId={membership.id}
        canModerate={membership.role === 'owner' || membership.role === 'admin'}
        today={new Date().toISOString().slice(0, 10)}
        now={new Date().toISOString()}
      />
    </>
  );
}
