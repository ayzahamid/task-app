'use client';

import { usePathname, useRouter } from 'next/navigation';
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
import { TaskDrawer } from '@/components/tasks/task-drawer';
import {
  EMPTY_FILTERS,
  isFiltering,
  NO_FILTER,
  TaskToolbar,
  type Filters,
} from '@/components/tasks/task-toolbar';
import { dueLabel } from '@/lib/dates';
import { idle } from '@/lib/form';
import { useSubmitOnChange } from '@/lib/submit-on-change';
import type { Comment, Member, Task, User, WorkflowState, WorkspacePerson } from '@/lib/types';
import { cn } from '@/lib/utils';

const COLUMNS = 'grid-cols-[76px_1fr_84px_148px_140px_64px]';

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
      className="relative"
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
        className={state.error ? 'border-destructive' : undefined}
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
    <form ref={form} action={dispatch} onClick={(event) => event.stopPropagation()}>
      <input type="hidden" name="slug" value={shared.slug} />
      <input type="hidden" name="workspace" value={shared.workspace} />
      <input type="hidden" name="task" value={task.key} />

      <AssigneePicker
        name="member"
        members={shared.members}
        value={choice}
        onChange={setChoice}
        ghost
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
  tasks: Task[];
  states: WorkflowState[];
  people: WorkspacePerson[];
  /** Which task the URL says is open, and the comments the server loaded for it. */
  openKey: string | null;
  comments: Comment[];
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
  states,
  people,
  openKey: linked,
  comments,
  viewer,
  viewerId,
  canModerate,
  today,
  now,
}: Props) {
  const router = useRouter();
  const pathname = usePathname();
  const [loading, navigate] = useTransition();
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);

  // A stack rather than a single key, so walking into a subtask can be undone.
  // The last entry is what the drawer shows. The URL follows it so a link in an
  // email lands on the right task and its comments arrive with the page.
  const [trail, setTrail] = useState<string[]>(linked ? [linked] : []);
  const members = useMemo(() => people.map((person) => person.member), [people]);
  const shared = { slug, workspace, members };

  // Held by key rather than by object, so the drawer follows the fresh copy
  // after a save re-renders the page.
  const openKey = trail.at(-1) ?? null;
  const openTask = tasks.find((task) => task.key === openKey) ?? null;

  useEffect(() => {
    const url = openKey ? `${pathname}?task=${openKey}` : pathname;
    if (openKey === linked) return;
    // Replace rather than push, so browser back leaves the workspace instead of
    // walking through every task that was opened along the way.
    navigate(() => router.replace(url, { scroll: false }));
  }, [openKey, linked, pathname, router]);

  const open = (key: string) => setTrail([key]);
  const push = (key: string) => setTrail((stack) => [...stack, key]);
  const back = () => setTrail((stack) => stack.slice(0, -1));

  const keyById = useMemo(() => new Map(tasks.map((task) => [task.id, task.key])), [tasks]);

  const visible = useMemo(() => {
    const text = filters.text.trim().toLowerCase();

    return tasks.filter((task) => {
      if (text && !task.title.toLowerCase().includes(text)) return false;
      if (filters.state !== NO_FILTER && task.state.id !== filters.state) return false;
      if (filters.priority !== NO_FILTER && String(task.priority) !== filters.priority) {
        return false;
      }
      if (filters.assignee !== NO_FILTER && task.assignee?.id !== filters.assignee)
        return false;
      if (filters.hideDone && task.is_complete) return false;
      return true;
    });
  }, [tasks, filters]);

  const grouped = useMemo(() => {
    if (filters.grouping !== 'state') return [];

    return states
      .map((state) => ({
        state,
        rows: visible.filter((task) => task.state.id === state.id),
      }))
      .filter((group) => group.rows.length > 0);
  }, [visible, states, filters.grouping]);

  const body = () => {
    if (visible.length === 0) {
      return (
        <div className="flex flex-1 items-center justify-center p-10">
          <div className="max-w-sm text-center">
            <p className="font-medium">
              {tasks.length === 0 ? 'Nothing here yet' : 'Nothing matches'}
            </p>
            <p className="mt-1 text-muted-foreground">
              {tasks.length === 0
                ? 'Use New task above. Once one exists you can add subtasks inside it.'
                : 'Loosen the filters to see more.'}
            </p>
          </div>
        </div>
      );
    }

    if (filters.grouping === 'tree') {
      // Indentation only tells the truth when the whole tree is present, so a
      // filtered tree falls back to flat rows with the parent named instead.
      const whole = !isFiltering(filters);

      return visible.map((task) => (
        <Row
          key={task.id}
          shared={shared}
          task={task}
          states={states}
          indent={whole ? task.depth : 0}
          parentKey={
            whole ? undefined : task.parent_id ? keyById.get(task.parent_id) : undefined
          }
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
            parentKey={task.parent_id ? keyById.get(task.parent_id) : undefined}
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
        onChange={setFilters}
        states={states}
        members={members}
        showing={visible.length}
        total={tasks.length}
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
          <span className="pl-1.5">Assignee</span>
          <span className="pl-1.5">State</span>
          <span className="text-right">Due</span>
        </div>

        {body()}
      </div>

      {openTask ? (
        <TaskDrawer
          key={openTask.id}
          slug={slug}
          workspace={workspace}
          task={openTask}
          subtasks={tasks.filter((child) => child.parent_id === openTask.id)}
          states={states}
          people={people}
          members={members}
          // Only the comments the server actually loaded for this task. While
          // the URL is catching up they belong to the task left behind.
          comments={linked === openTask.key ? comments : []}
          commentsLoading={loading || linked !== openTask.key}
          viewer={viewer}
          viewerId={viewerId}
          canModerate={canModerate}
          now={now}
          parentKey={openTask.parent_id ? keyById.get(openTask.parent_id) : undefined}
          onOpen={push}
          onBack={trail.length > 1 ? back : undefined}
          onClose={() => setTrail([])}
        />
      ) : null}
    </>
  );
}
