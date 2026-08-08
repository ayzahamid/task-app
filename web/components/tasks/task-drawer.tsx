'use client';

import { ChevronLeft, LoaderCircle, Trash2 } from 'lucide-react';
import { useActionState, useRef, useState } from 'react';
import { useFormStatus } from 'react-dom';

import { moveTask, saveTask } from '@/app/[slug]/actions';
import { MemberAvatar } from '@/components/org/member-avatar';
import { DeleteTaskDialog } from '@/components/tasks/delete-task-dialog';
import { DescriptionField } from '@/components/tasks/description-field';
import {
  AssigneePicker,
  PriorityPicker,
  StatePicker,
  UNASSIGNED,
} from '@/components/tasks/pickers';
import { TaskComments } from '@/components/tasks/task-comments';
import { TaskDialog } from '@/components/tasks/task-dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Sheet, SheetContent, SheetTitle } from '@/components/ui/sheet';
import { fieldError, idle } from '@/lib/form';
import { useDraft, useSubmitOnChange } from '@/lib/submit-on-change';
import type { Comment, Member, Task, User, WorkflowState, WorkspacePerson } from '@/lib/types';
import { cn } from '@/lib/utils';

function SaveIndicator({ error }: { error: string | null }) {
  const { pending } = useFormStatus();

  if (pending) return <span className="text-muted-foreground">Saving</span>;
  if (error) return <span className="text-destructive">{error}</span>;
  return null;
}

function Section({ title, action }: { title: string; action?: React.ReactNode }) {
  return (
    <div className="mb-1 flex h-7 items-center gap-2 border-b">
      <span className="text-[11px] font-medium tracking-wider text-muted-foreground uppercase">
        {title}
      </span>
      {action ? <span className="ml-auto">{action}</span> : null}
    </div>
  );
}

function Property({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid min-h-8 grid-cols-[76px_1fr] items-center gap-2">
      <span className="text-muted-foreground">{label}</span>
      {children}
    </div>
  );
}

const ghost =
  'border-transparent bg-transparent shadow-none hover:border-input focus:border-input';

type Props = {
  slug: string;
  workspace: string;
  task: Task;
  subtasks: Task[];
  states: WorkflowState[];
  people: WorkspacePerson[];
  members: Member[];
  comments: Comment[];
  /** How many older ones are behind the page that arrived. */
  olderComments: number;
  commentsLoading: boolean;
  viewer: User;
  viewerId: string;
  canModerate: boolean;
  now: string;
  parentKey?: string;
  onOpen: (key: string) => void;
  /** Present only when the drawer walked here from another task. */
  onBack?: () => void;
  onClose: () => void;
};

/** Removing a subtask from the parent, without opening it first. */
function SubtaskDelete({
  slug,
  workspace,
  task,
}: {
  slug: string;
  workspace: string;
  task: Task;
}) {
  const [open, setOpen] = useState(false);

  return (
    <>
      <Button
        variant="ghost"
        size="icon-xs"
        aria-label={`Delete ${task.key}`}
        onClick={() => setOpen(true)}
        className="shrink-0 opacity-0 group-hover/child:opacity-100 focus-visible:opacity-100"
      >
        <Trash2 />
      </Button>
      <DeleteTaskDialog
        slug={slug}
        workspace={workspace}
        task={task}
        open={open}
        onOpenChange={setOpen}
      />
    </>
  );
}

export function TaskDrawer({
  slug,
  workspace,
  task,
  subtasks,
  states,
  people,
  members,
  comments,
  olderComments,
  commentsLoading,
  viewer,
  viewerId,
  canModerate,
  now,
  parentKey,
  onOpen,
  onBack,
  onClose,
}: Props) {
  const [saved, save] = useActionState(saveTask, idle);
  const [moved, move] = useActionState(moveTask, idle);
  const details = useRef<HTMLFormElement>(null);

  const state = useSubmitOnChange(task.state.id);
  // Both ride the details form, which holds every other field with them.
  const saveDetails = () => details.current?.requestSubmit();
  const assignee = useSubmitOnChange(task.assignee?.id ?? UNASSIGNED, saveDetails);
  const priority = useSubmitOnChange(String(task.priority), saveDetails);

  const title = useDraft(task.title);
  const description = useDraft(task.description);
  const startDate = useDraft(task.start_date ?? '');
  const dueDate = useDraft(task.due_date ?? '');
  const dirty = title.changed || description.changed || startDate.changed || dueDate.changed;

  const [addingChild, setAddingChild] = useState(false);
  const [deleting, setDeleting] = useState(false);

  // Every editable field sits in one form, so a submit writes a consistent
  // whole instead of racing several partial saves.
  const commit = () => {
    if (dirty) details.current?.requestSubmit();
  };

  const done = task.total_descendant_count - task.open_descendant_count;
  const scope = (
    <>
      <input type="hidden" name="slug" value={slug} />
      <input type="hidden" name="workspace" value={workspace} />
      <input type="hidden" name="task" value={task.key} />
    </>
  );

  return (
    <>
      <Sheet open onOpenChange={(next) => !next && onClose()}>
        <SheetContent className="w-full gap-0 p-0 sm:max-w-110">
          <header className="flex h-12 shrink-0 items-center gap-2 border-b pr-11 pl-2">
            {onBack ? (
              <Button variant="ghost" size="icon-xs" onClick={onBack} aria-label="Back">
                <ChevronLeft />
              </Button>
            ) : (
              <span className="w-1" />
            )}

            <SheetTitle className="tabular font-medium">{task.key}</SheetTitle>

            {parentKey ? (
              <button
                type="button"
                onClick={() => onOpen(parentKey)}
                className="tabular text-muted-foreground hover:text-foreground hover:underline"
              >
                in {parentKey}
              </button>
            ) : null}

            <span className="ml-auto flex items-center gap-1">
              <SaveIndicator error={saved.field ? null : saved.error} />

              <Button
                variant="ghost"
                size="icon-xs"
                aria-label={`Delete ${task.key}`}
                onClick={() => setDeleting(true)}
              >
                <Trash2 />
              </Button>
            </span>
          </header>

          <div className="min-h-0 flex-1 space-y-6 overflow-y-auto p-4">
            {/* One block, two forms. State saves through its own endpoint with
                its own rules, but it is another property and should read as
                the next row rather than float below a gap. */}
            <div>
              <form ref={details} action={save} className="space-y-2">
                {scope}

                <Input
                  name="title"
                  value={title.value}
                  onChange={(event) => title.setValue(event.target.value)}
                  onBlur={commit}
                  aria-label="Title"
                  className={cn(
                    'h-auto px-2 py-1 text-base leading-snug font-medium',
                    ghost,
                    fieldError(saved, 'title') && 'border-destructive',
                  )}
                />
                {fieldError(saved, 'title') ? (
                  <p className="px-2 text-destructive">{fieldError(saved, 'title')}</p>
                ) : null}

                <DescriptionField
                  value={description.value}
                  onChange={description.setValue}
                  onCommit={commit}
                  className={ghost}
                />

                <div className="pt-2">
                  <Section title="Properties" />

                  <Property label="Assignee">
                    <AssigneePicker
                      name="member"
                      members={members}
                      current={task.assignee}
                      value={assignee.choice}
                      onChange={assignee.setChoice}
                      ghost
                      className="w-full"
                    />
                  </Property>

                  <Property label="Priority">
                    <PriorityPicker
                      name="priority"
                      value={priority.choice}
                      onChange={priority.setChoice}
                      ghost
                      className="w-full"
                    />
                  </Property>

                  <Property label="Starts">
                    <Input
                      name="start_date"
                      type="date"
                      value={startDate.value}
                      onChange={(event) => startDate.setValue(event.target.value)}
                      onBlur={commit}
                      className={cn('tabular w-full', ghost)}
                    />
                  </Property>

                  <Property label="Due">
                    <Input
                      name="due_date"
                      type="date"
                      value={dueDate.value}
                      onChange={(event) => dueDate.setValue(event.target.value)}
                      onBlur={commit}
                      className={cn(
                        'tabular w-full',
                        ghost,
                        fieldError(saved, 'due_date') && 'border-destructive',
                      )}
                    />
                  </Property>
                </div>
              </form>

              <form ref={state.form} action={move}>
                {scope}
                <Property label="State">
                  <StatePicker
                    name="state"
                    states={states}
                    value={state.choice}
                    onChange={state.setChoice}
                    ghost
                    className="w-full"
                  />
                </Property>
              </form>

              {fieldError(saved, 'due_date') ? (
                <p className="mt-1 px-2 text-destructive">{fieldError(saved, 'due_date')}</p>
              ) : null}
              {moved.error ? (
                <p
                  role="alert"
                  className="mt-2 rounded-md bg-destructive/10 px-2 py-1.5 text-destructive"
                >
                  {moved.error}
                </p>
              ) : null}
            </div>

            <div>
              <Section
                title={
                  task.total_descendant_count > 0
                    ? `Subtasks · ${done} of ${task.total_descendant_count} done`
                    : 'Subtasks'
                }
                action={
                  <Button
                    variant="ghost"
                    size="icon-xs"
                    aria-label={`Add a subtask inside ${task.key}`}
                    onClick={() => setAddingChild(true)}
                  >
                    +
                  </Button>
                }
              />

              {subtasks.length === 0 ? (
                <p className="py-2 text-muted-foreground">
                  Nothing inside this yet. Anything added here has to finish before this can.
                </p>
              ) : (
                subtasks.map((child) => (
                  <div
                    key={child.id}
                    className="group/child flex h-8 items-center gap-2 border-b px-1 last:border-0 hover:bg-accent"
                  >
                    <button
                      type="button"
                      onClick={() => onOpen(child.key)}
                      className="flex min-w-0 flex-1 items-center gap-2 text-left"
                    >
                      <span
                        className="size-1.5 shrink-0 rounded-full"
                        style={{ background: child.state.color }}
                      />
                      <span className="tabular shrink-0 text-muted-foreground">
                        {child.key}
                      </span>
                      <span
                        className={cn(
                          'min-w-0 flex-1 truncate',
                          child.is_complete && 'text-muted-foreground line-through',
                        )}
                      >
                        {child.title}
                      </span>
                      {child.total_descendant_count > 0 ? (
                        <span className="tabular shrink-0 text-[11px] text-muted-foreground">
                          {child.total_descendant_count - child.open_descendant_count}/
                          {child.total_descendant_count}
                        </span>
                      ) : null}
                      {child.assignee ? (
                        <MemberAvatar user={child.assignee.user} className="size-4" />
                      ) : null}
                    </button>

                    <SubtaskDelete slug={slug} workspace={workspace} task={child} />
                  </div>
                ))
              )}
            </div>

            <div>
              <Section
                title={
                  comments.length + olderComments > 0
                    ? `Comments · ${comments.length + olderComments}`
                    : 'Comments'
                }
                action={
                  commentsLoading ? (
                    <LoaderCircle className="size-3.5 animate-spin text-muted-foreground" />
                  ) : null
                }
              />

              {commentsLoading ? (
                <div className="space-y-2 py-2">
                  <div className="h-3 w-1/3 rounded bg-muted" />
                  <div className="h-3 w-2/3 rounded bg-muted" />
                </div>
              ) : (
                <TaskComments
                  slug={slug}
                  workspace={workspace}
                  taskKey={task.key}
                  comments={comments}
                  older={olderComments}
                  people={people}
                  viewer={viewer}
                  viewerId={viewerId}
                  canModerate={canModerate}
                  now={now}
                />
              )}
            </div>
          </div>
        </SheetContent>
      </Sheet>

      {/* Keyed by task, so an error raised against one never shows up on the
          next one the drawer walks to. */}
      <TaskDialog
        key={`add-${task.key}`}
        slug={slug}
        workspace={workspace}
        members={members}
        parentKey={task.key}
        open={addingChild}
        onOpenChange={setAddingChild}
      />
      <DeleteTaskDialog
        key={`delete-${task.key}`}
        slug={slug}
        workspace={workspace}
        task={task}
        open={deleting}
        onOpenChange={setDeleting}
        onDeleted={onClose}
      />
    </>
  );
}
