'use client';

import { useActionState, useEffect, useState } from 'react';
import { useFormStatus } from 'react-dom';

import { createWorkspace } from '@/app/[slug]/actions';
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
import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { fieldError, idle } from '@/lib/form';

function Create() {
  const { pending } = useFormStatus();

  return (
    <Button type="submit" disabled={pending}>
      {pending ? 'Creating' : 'Create workspace'}
    </Button>
  );
}

export function NewWorkspaceDialog({ slug, icon }: { slug: string; icon?: React.ReactNode }) {
  const [state, dispatch] = useActionState(createWorkspace, idle);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (state.saved) setOpen(false);
  }, [state]);

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="mx-2 flex h-7 w-[calc(100%-1rem)] items-center gap-2 rounded-md px-2 text-muted-foreground hover:bg-accent hover:text-foreground"
      >
        <span className="grid w-5 shrink-0 place-items-center [&_svg]:size-3.5">{icon}</span>
        New workspace
      </button>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-md">
          <form action={dispatch}>
            <input type="hidden" name="slug" value={slug} />

            <DialogHeader>
              <DialogTitle>New workspace</DialogTitle>
              <DialogDescription>
                A workspace holds its own tasks and its own workflow.
              </DialogDescription>
            </DialogHeader>

            <div className="space-y-4 py-4">
              <Field data-invalid={Boolean(fieldError(state, 'name'))}>
                <FieldLabel htmlFor="name">Name</FieldLabel>
                <Input id="name" name="name" autoFocus required />
                <FieldError>{fieldError(state, 'name')}</FieldError>
              </Field>

              <Field data-invalid={Boolean(fieldError(state, 'key'))}>
                <FieldLabel htmlFor="key">Key</FieldLabel>
                <Input
                  id="key"
                  name="key"
                  maxLength={5}
                  className="tabular w-28 uppercase"
                  autoCapitalize="characters"
                />
                <FieldDescription>
                  Two to five letters. Task keys are built from it, so Engineering gives ENG-1,
                  ENG-2 and so on. Leave it blank and one is worked out from the name.
                </FieldDescription>
                <FieldError>{fieldError(state, 'key')}</FieldError>
              </Field>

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
              <Create />
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}
