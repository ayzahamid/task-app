'use client';

import { useActionState, useEffect } from 'react';

import { deleteTask } from '@/app/[slug]/actions';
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
import { idle } from '@/lib/form';
import type { Task } from '@/lib/types';

type Props = {
  slug: string;
  workspace: string;
  task: Task;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onDeleted?: () => void;
};

export function DeleteTaskDialog({
  slug,
  workspace,
  task,
  open,
  onOpenChange,
  onDeleted,
}: Props) {
  const [state, dispatch] = useActionState(deleteTask, idle);
  const inside = task.total_descendant_count;

  useEffect(() => {
    if (!state.saved) return;

    onOpenChange(false);
    onDeleted?.();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state]);

  const scope = (
    <>
      <input type="hidden" name="slug" value={slug} />
      <input type="hidden" name="workspace" value={workspace} />
      <input type="hidden" name="task" value={task.key} />
    </>
  );

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Delete {task.key}?</DialogTitle>
          <DialogDescription>
            {inside === 0
              ? 'It is kept rather than destroyed, so history still resolves.'
              : `There ${inside === 1 ? 'is 1 task' : `are ${inside} tasks`} inside it. Decide what happens to them.`}
          </DialogDescription>
        </DialogHeader>

        {state.error ? (
          <p role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-destructive">
            {state.error}
          </p>
        ) : null}

        <DialogFooter className="sm:flex-col sm:items-stretch sm:gap-2">
          {inside > 0 ? (
            <form action={dispatch}>
              {scope}
              <input type="hidden" name="promote" value="true" />
              <Button type="submit" variant="outline" className="w-full">
                Keep them, move them up a level
              </Button>
            </form>
          ) : null}

          <form action={dispatch}>
            {scope}
            <input type="hidden" name="promote" value="false" />
            <Button type="submit" variant="destructive" className="w-full">
              {inside > 0 ? `Delete all ${inside + 1}` : 'Delete'}
            </Button>
          </form>

          <DialogClose
            render={
              <Button type="button" variant="ghost" className="w-full">
                Cancel
              </Button>
            }
          />
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
