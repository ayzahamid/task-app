'use client';

import { useActionState, useEffect, useRef } from 'react';

import { assignTask, createTask, moveTask } from '@/app/[slug]/actions';
import { MemberAvatar } from '@/components/org/member-avatar';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { idle } from '@/lib/form';
import type { Member, Task, WorkflowState } from '@/lib/types';
import { cn } from '@/lib/utils';

type Shared = { slug: string; workspace: string };

function Progress({ done, total }: { done: number; total: number }) {
  return (
    <span className="flex shrink-0 items-center gap-1.5">
      <span className="h-[3px] w-10 overflow-hidden rounded-full bg-secondary">
        <span
          className="block h-full rounded-full bg-done"
          style={{ width: `${Math.round((done / total) * 100)}%` }}
        />
      </span>
      <span className="tabular text-muted-foreground">
        {done}/{total}
      </span>
    </span>
  );
}

function StatePicker({
  shared,
  task,
  states,
}: {
  shared: Shared;
  task: Task;
  states: WorkflowState[];
}) {
  const [state, dispatch] = useActionState(moveTask, idle);
  const form = useRef<HTMLFormElement>(null);

  return (
    <form ref={form} action={dispatch} className="shrink-0">
      <input type="hidden" name="slug" value={shared.slug} />
      <input type="hidden" name="workspace" value={shared.workspace} />
      <input type="hidden" name="task" value={task.key} />

      <Select
        name="state"
        defaultValue={task.state.id}
        onValueChange={() => form.current?.requestSubmit()}
      >
        <SelectTrigger size="sm" className="h-6 w-[124px]" title={state.error ?? undefined}>
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {states.map((option) => (
            <SelectItem key={option.id} value={option.id}>
              <span className="flex items-center gap-2">
                <span
                  className="size-1.5 shrink-0 rounded-full"
                  style={{ background: option.color }}
                />
                {option.name}
              </span>
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </form>
  );
}

function AssigneePicker({
  shared,
  task,
  members,
}: {
  shared: Shared;
  task: Task;
  members: Member[];
}) {
  const [, dispatch] = useActionState(assignTask, idle);
  const form = useRef<HTMLFormElement>(null);

  return (
    <form ref={form} action={dispatch} className="shrink-0">
      <input type="hidden" name="slug" value={shared.slug} />
      <input type="hidden" name="workspace" value={shared.workspace} />
      <input type="hidden" name="task" value={task.key} />

      <Select
        name="member"
        defaultValue={task.assignee?.id ?? 'none'}
        onValueChange={() => form.current?.requestSubmit()}
      >
        <SelectTrigger size="sm" className="h-6 w-[132px]">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="none">Nobody</SelectItem>
          {members.map((member) => (
            <SelectItem key={member.id} value={member.id}>
              <span className="flex items-center gap-2">
                <MemberAvatar user={member.user} className="size-4" />
                {member.user.display_name}
              </span>
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </form>
  );
}

function QuickAdd({ shared }: { shared: Shared }) {
  const [state, dispatch] = useActionState(createTask, idle);
  const form = useRef<HTMLFormElement>(null);

  useEffect(() => {
    if (!state.error) form.current?.reset();
  }, [state]);

  return (
    <form ref={form} action={dispatch} className="flex items-center gap-1.5 border-b px-3 py-2">
      <input type="hidden" name="slug" value={shared.slug} />
      <input type="hidden" name="workspace" value={shared.workspace} />
      <Input name="title" placeholder="Add a task and press enter" className="h-7" required />
      <Input
        name="parent"
        placeholder="Inside"
        className="tabular h-7 w-24 uppercase"
        aria-label="Key of the task this goes inside, if any"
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
  workspace: string;
  tasks: Task[];
  states: WorkflowState[];
  members: Member[];
};

export function TaskList({ slug, workspace, tasks, states, members }: Props) {
  const shared = { slug, workspace };

  return (
    <section className="rounded-lg border bg-card">
      <QuickAdd shared={shared} />

      {tasks.length === 0 ? (
        <p className="px-3 py-6 text-muted-foreground">
          Nothing here yet. Add a task above, then put another one inside it.
        </p>
      ) : (
        tasks.map((task) => (
          <div
            key={task.id}
            className="flex h-row items-center gap-3 border-b px-3 last:border-0 hover:bg-accent"
          >
            {/* Indent guides make the nesting readable without a tree widget. */}
            <span className="flex shrink-0" style={{ width: task.depth * 16 }}>
              {Array.from({ length: task.depth }).map((_, level) => (
                <span key={level} className="h-row w-4 border-l" />
              ))}
            </span>

            <span className="tabular w-16 shrink-0 text-muted-foreground">{task.key}</span>

            <span
              className={cn(
                'min-w-0 flex-1 truncate',
                task.is_complete && 'text-muted-foreground line-through',
              )}
            >
              {task.title}
            </span>

            {task.total_descendant_count > 0 ? (
              <Progress
                done={task.total_descendant_count - task.open_descendant_count}
                total={task.total_descendant_count}
              />
            ) : null}

            <AssigneePicker shared={shared} task={task} members={members} />
            <StatePicker shared={shared} task={task} states={states} />
          </div>
        ))
      )}
    </section>
  );
}
