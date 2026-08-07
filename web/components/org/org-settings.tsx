'use client';

import { useActionState } from 'react';
import { useFormStatus } from 'react-dom';

import { renameOrg } from '@/app/[slug]/actions';
import { OrgMark } from '@/components/shell/org-mark';
import { Band } from '@/components/shell/page-header';
import { Button } from '@/components/ui/button';
import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { fieldError, idle } from '@/lib/form';
import { useDraft } from '@/lib/submit-on-change';
import type { Org } from '@/lib/types';

function Save() {
  const { pending } = useFormStatus();

  return (
    <Button type="submit" disabled={pending}>
      {pending ? 'Saving' : 'Save'}
    </Button>
  );
}

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid h-row grid-cols-[160px_1fr] items-center gap-3 border-b px-4">
      <span className="text-muted-foreground">{label}</span>
      <span>{children}</span>
    </div>
  );
}

type Props = {
  org: Org;
  canManage: boolean;
  memberCount: number;
  workspaceCount: number;
};

export function OrgSettings({ org, canManage, memberCount, workspaceCount }: Props) {
  const [state, dispatch] = useActionState(renameOrg, idle);
  const name = useDraft(org.name);

  return (
    <div>
      <Band>Identity</Band>

      <div className="flex items-center gap-3 border-b px-4 py-4">
        <OrgMark name={name.value || org.name} slug={org.slug} className="size-10 text-sm" />
        <div>
          <p className="font-medium">{name.value || org.name}</p>
          <p className="tabular text-muted-foreground">/{org.slug}</p>
        </div>
      </div>

      {canManage ? (
        <form action={dispatch} className="max-w-md space-y-4 border-b px-4 py-4">
          <input type="hidden" name="slug" value={org.slug} />
          <Field data-invalid={Boolean(fieldError(state, 'name'))}>
            <FieldLabel htmlFor="name">Name</FieldLabel>
            <Input
              id="name"
              name="name"
              value={name.value}
              onChange={(event) => name.setValue(event.target.value)}
              required
            />
            <FieldDescription>
              Shown in the sidebar and on invites. The mark beside it is taken from the
              initials.
            </FieldDescription>
            <FieldError>{fieldError(state, 'name')}</FieldError>
          </Field>

          {state.error && !state.field ? (
            <p role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-destructive">
              {state.error}
            </p>
          ) : null}

          <div className="flex items-center gap-2">
            <Save />
            {name.changed ? (
              <Button type="button" variant="ghost" onClick={() => name.setValue(org.name)}>
                Reset
              </Button>
            ) : null}
          </div>
        </form>
      ) : null}

      <Band>Details</Band>

      <Fact label="Address">
        <span className="tabular">/{org.slug}</span>
      </Fact>
      <Fact label="People">{memberCount}</Fact>
      <Fact label="Workspaces">{workspaceCount}</Fact>

      <p className="px-4 py-3 text-muted-foreground">
        The address stays put when the name changes. It is in every link people have kept and in
        the address of every workspace underneath, so renaming is a label change rather than a
        move.
      </p>
    </div>
  );
}
