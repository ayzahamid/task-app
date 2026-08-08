'use client';

import { useActionState, useEffect, useState } from 'react';
import { useFormStatus } from 'react-dom';

import { saveTask } from '@/app/[slug]/actions';
import { AssigneePicker, PriorityPicker, UNASSIGNED } from '@/components/tasks/pickers';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Field, FieldError, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { fieldError, fieldValue, idle } from '@/lib/form';
import type { Member, WorkflowState } from '@/lib/types';

function Save({ label }: { label: string }) {
  const { pending } = useFormStatus();

  return (
    <Button type="submit" disabled={pending}>
      {pending ? 'Saving' : label}
    </Button>
  );
}

type Props = {
  slug: string;
  workspace: string;
  members: Member[];
  /** Pre-fills the parent when adding a subtask from a row. */
  parentKey?: string;
  /** Starts the task in a particular state, used by the plus on each group. */
  state?: WorkflowState;
  open: boolean;
  onOpenChange: (open: boolean) => void;
};

export function TaskDialog({
  slug,
  workspace,
  members,
  parentKey,
  state: startIn,
  open,
  onOpenChange,
}: Props) {
  const [state, dispatch] = useActionState(saveTask, idle);

  useEffect(() => {
    if (state.saved) onOpenChange(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <form action={dispatch}>
          <input type="hidden" name="slug" value={slug} />
          <input type="hidden" name="workspace" value={workspace} />
          {parentKey ? <input type="hidden" name="parent" value={parentKey} /> : null}
          {startIn ? <input type="hidden" name="state" value={startIn.id} /> : null}

          <DialogHeader>
            <DialogTitle>{parentKey ? `New task inside ${parentKey}` : 'New task'}</DialogTitle>
            <DialogDescription>
              {startIn
                ? `It will start in ${startIn.name}.`
                : 'It starts in the first state of the workflow.'}
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-4 py-4">
            <Field data-invalid={Boolean(fieldError(state, 'title'))}>
              <FieldLabel htmlFor="title">Title</FieldLabel>
              <Input
                id="title"
                name="title"
                placeholder="What needs doing"
                defaultValue={fieldValue(state, 'title')}
                autoFocus
                required
              />
              <FieldError>{fieldError(state, 'title')}</FieldError>
            </Field>

            <Field>
              <FieldLabel htmlFor="description">Description</FieldLabel>
              <Textarea
                id="description"
                name="description"
                rows={3}
                defaultValue={fieldValue(state, 'description')}
                placeholder="Anything worth knowing before starting"
              />
            </Field>

            <div className="grid grid-cols-2 gap-4">
              <Field>
                <FieldLabel htmlFor="member">Assignee</FieldLabel>
                <AssigneePicker
                  name="member"
                  members={members}
                  value={UNASSIGNED}
                  size="default"
                />
              </Field>

              <Field>
                <FieldLabel htmlFor="priority">Priority</FieldLabel>
                <PriorityPicker name="priority" value="2" size="default" />
              </Field>

              <Field>
                <FieldLabel htmlFor="start_date">Starts</FieldLabel>
                <Input id="start_date" name="start_date" type="date" defaultValue={fieldValue(state, 'start_date')} />
              </Field>

              <Field data-invalid={Boolean(fieldError(state, 'due_date'))}>
                <FieldLabel htmlFor="due_date">Due</FieldLabel>
                <Input id="due_date" name="due_date" type="date" defaultValue={fieldValue(state, 'due_date')} />
                <FieldError>{fieldError(state, 'due_date')}</FieldError>
              </Field>
            </div>

            {state.error && !state.field ? (
              <p
                role="alert"
                className="rounded-md bg-destructive/10 px-3 py-2 text-destructive"
              >
                {state.error}
              </p>
            ) : null}
          </div>

          <DialogFooter>
            <DialogClose
              render={
                <Button type="button" variant="outline">
                  Cancel
                </Button>
              }
            />
            <Save label="Create task" />
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Owns the open state so a page can just drop in a button. */
export function NewTaskButton({
  label = 'New task',
  variant = 'default',
  size = 'sm',
  srLabel,
  ...props
}: Omit<Props, 'open' | 'onOpenChange'> & {
  label?: React.ReactNode;
  variant?: 'default' | 'ghost';
  size?: 'sm' | 'icon-xs';
  srLabel?: string;
}) {
  const [open, setOpen] = useState(false);

  return (
    <>
      <Button variant={variant} size={size} onClick={() => setOpen(true)} aria-label={srLabel}>
        {label}
      </Button>
      <TaskDialog {...props} open={open} onOpenChange={setOpen} />
    </>
  );
}
