'use client';

import { LoaderCircle } from 'lucide-react';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useActionState, useEffect, useMemo, useState, useTransition } from 'react';

import { assignTask, moveTask } from '@/app/[slug]/actions';
import {
  AssigneePicker,
  PRIORITIES,
  PriorityMark,
  StatePicker,
  UNASSIGNED,
} from '@/components/tasks/pickers';
import { NewTaskButton } from '@/components/tasks/task-dialog';
import { Button } from '@/components/ui/button';
import { TaskDrawer } from '@/components/tasks/task-drawer';
import { TaskToolbar, type Grouping } from '@/components/tasks/task-toolbar';
import { dueLabel } from '@/lib/dates';
import { EMPTY_FILTERS, isFiltering, useTaskFilters } from '@/lib/task-filters';
import { idle } from '@/lib/form';
import { useSubmitOnChange } from '@/lib/submit-on-change';
import type {
  Comment,
  Member,
  PageInfo,
  Task,
  User,
  WorkflowState,
  WorkspacePerson,
} from '@/lib/types';
import { cn } from '@/lib/utils';

// minmax(0, ...) on every flexible track. Without it a grid item defaults to
// min-width: auto, so one long assignee name widens the column and shunts the
// state control out of line with the rows above it.
const COLUMNS =
  'grid-cols-[68px_minmax(0,1fr)_76px_minmax(0,168px)_minmax(0,152px)_72px]';

function Progress({ done, total }: { done: number; total: number }) {
  return (
    <span className="flex items-center gap-1.5" title={`${done} of ${total} finished`}>
      <span className="h-0.75 w-7 overflow-hidden rounded-full bg-secondary">
        <span
          className="block h-full rounded-full bg-done"
          style={{ width: `${Math.round((done / total) * 100)}%` }}
        />
      </span>
      <span className="tabular text-[11px] text-muted-foreground">
        {done}/{total}
      </span>
    </span>
  );
}

type Shared = { slug: string; workspace: string; members: Member[] };

function InlineState({
  shared,
  task,
  states,
}: {
  shared: Shared;
  task: Task;
  states: WorkflowState[];
}) {
  const [state, dispatch] = useActionState(moveTask, idle);
  const { form, choice, setChoice } = useSubmitOnChange(task.state.id);

  return (
    <form
      ref={form}
      action={dispatch}
      className="relative min-w-0"
      onClick={(event) => event.stopPropagation()}
    >
      <input type="hidden" name="slug" value={shared.slug} />
      <input type="hidden" name="workspace" value={shared.workspace} />
      <input type="hidden" name="task" value={task.key} />

      <StatePicker
        name="state"
        states={states}
        value={choice}
        onChange={setChoice}
        ghost
        className={cn('w-full', state.error && 'border-destructive')}
      />

      {state.error ? (
        <p
          role="alert"
          className="absolute top-7 right-0 z-20 w-64 rounded-md border bg-popover px-2 py-1.5 text-destructive shadow-md"
        >
          {state.error}
        </p>
      ) : null}
    </form>
  );
}

function InlineAssignee({ shared, task }: { shared: Shared; task: Task }) {
  const [, dispatch] = useActionState(assignTask, idle);
  const { form, choice, setChoice } = useSubmitOnChange(task.assignee?.id ?? UNASSIGNED);

  return (
    <form
      ref={form}
      action={dispatch}
      className="min-w-0"
      onClick={(event) => event.stopPropagation()}
    >
      <input type="hidden" name="slug" value={shared.slug} />
      <input type="hidden" name="workspace" value={shared.workspace} />
      <input type="hidden" name="task" value={task.key} />

      <AssigneePicker
        name="member"
        members={shared.members}
        current={task.assignee}
        value={choice}
        onChange={setChoice}
        ghost
        className="w-full"
      />
    </form>
  );
}

function Row({
  shared,
  task,
  states,
  indent,
  parentKey,
  today,
  onOpen,
}: {
  shared: Shared;
  task: Task;
  states: WorkflowState[];
  indent: number;
  parentKey?: string;
  today: string;
  onOpen: () => void;
}) {
  const due = dueLabel(task.due_date, today);

  return (
    <div
      role="button"
      tabIndex={0}
      onClick={onOpen}
      onKeyDown={(event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          onOpen();
        }
      }}
      className={cn(
        'group grid h-row cursor-pointer items-center gap-3 border-b px-4 hover:bg-background',
        'focus-visible:bg-background focus-visible:outline-none',
        COLUMNS,
      )}
    >
      <span className="tabular truncate text-muted-foreground">{task.key}</span>

      <span className="flex min-w-0 items-center">
        {Array.from({ length: indent }).map((_, level) => (
          <span key={level} className="h-row w-4 shrink-0 border-l" />
        ))}
        <span
          className={cn('size-1.5 shrink-0 rounded-full', indent > 0 && 'ml-2')}
          style={{ background: task.state.color }}
        />
        <span
          className={cn(
            'ml-2 truncate',
            task.is_complete && 'text-muted-foreground line-through',
          )}
          title={task.description || task.title}
        >
          {task.title}
        </span>
        <span
          className="ml-2 flex shrink-0 items-center gap-1"
          title={PRIORITIES[task.priority]?.label}
        >
          <PriorityMark priority={task.priority} />
          <span className={cn('tabular text-[11px]', PRIORITIES[task.priority]?.text)}>
            P{task.priority}
          </span>
        </span>
        {parentKey ? (
          <span className="tabular ml-2 shrink-0 text-[11px] text-muted-foreground">
            in {parentKey}
          </span>
        ) : null}
      </span>

      <span>
        {task.total_descendant_count > 0 ? (
          <Progress
            done={task.total_descendant_count - task.open_descendant_count}
            total={task.total_descendant_count}
          />
        ) : null}
      </span>

      <InlineAssignee shared={shared} task={task} />
      <InlineState shared={shared} task={task} states={states} />

      <span
        className={cn(
          'tabular truncate text-right text-[11px]',
          due?.late && !task.is_complete ? 'text-destructive' : 'text-muted-foreground',
        )}
      >
        {due?.text ?? ''}
      </span>
    </div>
  );
}

function GroupHeading({
  shared,
  state,
  count,
}: {
  shared: Shared;
  state: WorkflowState;
  count: number;
}) {
  return (
    <div className="group sticky top-8 z-10 flex h-8 items-center gap-2 border-y bg-background px-4">
      <span className="size-1.5 shrink-0 rounded-full" style={{ background: state.color }} />
      <span className="font-medium">{state.name}</span>
      <span className="tabular text-muted-foreground">{count}</span>

      <span className="ml-auto opacity-0 focus-within:opacity-100 group-hover:opacity-100">
        <NewTaskButton
          {...shared}
          state={state}
          label="+"
          variant="ghost"
          size="icon-xs"
          srLabel={`Add a task in ${state.name}`}
        />
      </span>
    </div>
  );
}

type Props = {
  slug: string;
  workspace: string;
  /** One page of tasks, already filtered by the server. */
  tasks: Task[];
  page: PageInfo;
  /** Every task the filters match, not just the ones on this page. */
  totalTasks: number;
  perPage: number;
  states: WorkflowState[];
  people: WorkspacePerson[];
  /** What the URL says is open, and everything the server loaded for it. */
  openKey: string | null;
  openTask: Task | null;
  subtasks: Task[];
  comments: Comment[];
  olderComments: number;
  viewer: User;
  viewerId: string;
  canModerate: boolean;
  /** The server's idea of today, so due labels render the same on both sides. */
  today: string;
  /** The server's clock, so comment times agree on both sides. */
  now: string;
};

export function TaskTable({
  slug,
  workspace,
  tasks,
  page,
  totalTasks,
  perPage,
  states,
  people,
  openKey: linked,
  openTask,
  subtasks,
  comments,
  olderComments,
  viewer,
  viewerId,
  canModerate,
  today,
  now,
}: Props) {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const [navigating, navigate] = useTransition();
  const { filters, applied, set, showMore, loading } = useTaskFilters();

  // Grouping only changes how the same tasks are drawn, so it stays here rather
  // than going to the server and back.
  const [grouping, setGrouping] = useState<Grouping>('state');

  // A stack rather than a single key, so walking into a subtask can be undone.
  // The last entry is what the drawer shows.
  const [trail, setTrail] = useState<string[]>(linked ? [linked] : []);
  const members = useMemo(() => people.map((person) => person.member), [people]);
  const shared = { slug, workspace, members };

  const openKey = trail.at(-1) ?? null;

  useEffect(() => {
    if (openKey === linked) return;

    // The filters have to survive opening a task, so the rest of the query is
    // carried rather than replaced.
    const next = new URLSearchParams(params);
    if (openKey) next.set('task', openKey);
    else next.delete('task');

    const query = next.toString();
    // Replace rather than push, so browser back leaves the workspace instead of
    // walking through every task that was opened along the way.
    navigate(() =>
      router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false }),
    );
  }, [openKey, linked, pathname, params, router]);

  const open = (key: string) => setTrail([key]);
  const push = (key: string) => setTrail((stack) => [...stack, key]);
  const back = () => setTrail((stack) => stack.slice(0, -1));

  // No filtering here. The server did it, because it is the only one holding
  // every task rather than the page that happened to arrive.
  const grouped = useMemo(() => {
    if (grouping !== 'state') return [];

    return states
      .map((state) => ({ state, rows: tasks.filter((task) => task.state.id === state.id) }))
      .filter((group) => group.rows.length > 0);
  }, [tasks, states, grouping]);

  const body = () => {
    if (tasks.length === 0) {
      return (
        <div className="flex flex-1 items-center justify-center p-10">
          <div className="max-w-sm text-center">
            <p className="font-medium">
              {isFiltering(applied) ? 'Nothing matches' : 'Nothing here yet'}
            </p>
            <p className="mt-1 text-muted-foreground">
              {isFiltering(applied)
                ? 'Loosen the filters to see more.'
                : 'Use New task above. Once one exists you can add subtasks inside it.'}
            </p>
          </div>
        </div>
      );
    }

    if (grouping === 'tree') {
      // Indentation only tells the truth when a whole branch is present. An
      // unfiltered page is whole branches by construction; a filtered one is a
      // flat list of matches, so it names each parent instead.
      const whole = !isFiltering(applied);

      return tasks.map((task) => (
        <Row
          key={task.id}
          shared={shared}
          task={task}
          states={states}
          indent={whole ? task.depth : 0}
          parentKey={whole ? undefined : (task.parent_key ?? undefined)}
          today={today}
          onOpen={() => open(task.key)}
        />
      ));
    }

    return grouped.map((group) => (
      <div key={group.state.id}>
        <GroupHeading shared={shared} state={group.state} count={group.rows.length} />
        {group.rows.map((task) => (
          <Row
            key={task.id}
            shared={shared}
            task={task}
            states={states}
            indent={0}
            parentKey={task.parent_key ?? undefined}
            today={today}
            onOpen={() => open(task.key)}
          />
        ))}
      </div>
    ));
  };

  return (
    <>
      <TaskToolbar
        filters={filters}
        onChange={set}
        onClear={() => set(EMPTY_FILTERS)}
        grouping={grouping}
        onGrouping={setGrouping}
        states={states}
        members={members}
        showing={tasks.length}
        total={totalTasks}
        loading={loading || navigating}
      />

      <div className="min-h-0 flex-1 overflow-y-auto">
        <div
          className={cn(
            'sticky top-0 z-20 grid h-8 items-center gap-3 border-b bg-background px-4',
            'text-[11px] font-medium tracking-wider text-muted-foreground uppercase',
            COLUMNS,
          )}
        >
          <span>Key</span>
          <span>Task</span>
          <span>Progress</span>
          <span className="pl-2.5">Assignee</span>
          <span className="pl-2.5">State</span>
          <span className="pr-2 text-right">Due</span>
        </div>

        {body()}

        {page.has_more ? (
          <div className="flex justify-center border-t p-3">
            <Button
              variant="outline"
              size="sm"
              disabled={loading || navigating}
              onClick={() => showMore(page.limit + perPage)}
            >
              {loading || navigating ? (
                <LoaderCircle className="animate-spin" />
              ) : null}
              Show more
            </Button>
          </div>
        ) : null}
      </div>

      {openTask && linked === openTask.key ? (
        <TaskDrawer
          key={openTask.id}
          slug={slug}
          workspace={workspace}
          task={openTask}
          // Its children come from the server too, so they do not depend on
          // this page holding them or on a filter having spared them.
          subtasks={subtasks}
          states={states}
          people={people}
          members={members}
          comments={comments}
          olderComments={olderComments}
          commentsLoading={navigating}
          viewer={viewer}
          viewerId={viewerId}
          canModerate={canModerate}
          now={now}
          parentKey={openTask.parent_key ?? undefined}
          onOpen={push}
          onBack={trail.length > 1 ? back : undefined}
          onClose={() => setTrail([])}
        />
      ) : null}
    </>
  );
}
