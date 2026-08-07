'use client';

import { useActionState, useState } from 'react';

import { removeMember, setAccess, setRole } from '@/app/[slug]/actions';
import { MemberAvatar } from '@/components/org/member-avatar';
import { RoleSelect } from '@/components/org/role-select';
import { Band } from '@/components/shell/page-header';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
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
import { useSubmitOnChange } from '@/lib/submit-on-change';
import type { Member, OrgRole, Workspace } from '@/lib/types';
import { cn } from '@/lib/utils';

const ROLES: OrgRole[] = ['owner', 'admin', 'member', 'guest'];
const COLUMNS = 'grid-cols-[minmax(0,1fr)_minmax(0,1fr)_128px_170px_88px]';

function scopeOf(slug: string) {
  return <input type="hidden" name="slug" value={slug} />;
}

function RolePicker({ slug, member }: { slug: string; member: Member }) {
  const [state, dispatch] = useActionState(setRole, idle);
  const { form, choice, setChoice } = useSubmitOnChange(member.role);

  return (
    <form ref={form} action={dispatch} title={state.error ?? undefined}>
      {scopeOf(slug)}
      <input type="hidden" name="id" value={member.id} />
      <RoleSelect name="role" value={choice as OrgRole} options={ROLES} onChange={setChoice} />
    </form>
  );
}

function AccessDialog({
  slug,
  member,
  workspaces,
  open,
  onOpenChange,
}: {
  slug: string;
  member: Member;
  workspaces: Workspace[];
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const [state, dispatch] = useActionState(setAccess, idle);
  const [restricted, setRestricted] = useState(member.restricted);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <form action={dispatch}>
          {scopeOf(slug)}
          <input type="hidden" name="id" value={member.id} />
          <input type="hidden" name="restricted" value={String(restricted)} />

          <DialogHeader>
            <DialogTitle>What {member.user.display_name} can see</DialogTitle>
            <DialogDescription>
              An admin runs the organisation, so only members and guests can be held to a list.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-3 py-4">
            <label className="flex items-center gap-2">
              <Checkbox
                checked={restricted}
                onCheckedChange={(next) => setRestricted(next === true)}
              />
              <span>Limit them to certain workspaces</span>
            </label>

            {restricted ? (
              <div className="space-y-2 pl-6">
                {workspaces.map((workspace) => (
                  <label key={workspace.id} className="flex items-center gap-2">
                    <Checkbox
                      name="workspaces"
                      value={workspace.key}
                      defaultChecked={member.workspace_keys?.includes(workspace.key)}
                    />
                    <span className="tabular text-muted-foreground">{workspace.key}</span>
                    <span>{workspace.name}</span>
                  </label>
                ))}
              </div>
            ) : (
              <p className="pl-6 text-muted-foreground">
                They see every workspace, including any made later.
              </p>
            )}

            {state.error ? (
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
            <Button type="submit">Save</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function Access({
  slug,
  member,
  workspaces,
  canManage,
}: {
  slug: string;
  member: Member;
  workspaces: Workspace[];
  canManage: boolean;
}) {
  const [open, setOpen] = useState(false);
  const everything = !member.restricted || member.role === 'owner' || member.role === 'admin';

  const label = everything ? (
    <span className="text-muted-foreground">Every workspace</span>
  ) : (
    <span className="flex flex-wrap items-center gap-1">
      {(member.workspace_keys ?? []).map((key) => (
        <Badge key={key} variant="secondary" className="tabular">
          {key}
        </Badge>
      ))}
    </span>
  );

  if (!canManage) return <span className="truncate">{label}</span>;

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="truncate rounded-md px-1.5 py-0.5 text-left hover:bg-background"
      >
        {label}
      </button>
      <AccessDialog
        key={`${member.id}-${member.workspace_keys.join()}`}
        slug={slug}
        member={member}
        workspaces={workspaces}
        open={open}
        onOpenChange={setOpen}
      />
    </>
  );
}

function Remove({ slug, member, self }: { slug: string; member: Member; self: boolean }) {
  const [state, dispatch] = useActionState(removeMember, idle);

  return (
    <form action={dispatch} className="text-right" title={state.error ?? undefined}>
      {scopeOf(slug)}
      <input type="hidden" name="id" value={member.id} />
      <input type="hidden" name="self" value={String(self)} />
      <Button variant="ghost" size="sm" type="submit">
        {self ? 'Leave' : 'Remove'}
      </Button>
    </form>
  );
}

type Props = {
  slug: string;
  members: Member[];
  workspaces: Workspace[];
  viewerId: string;
  canManage: boolean;
};

export function MemberList({ slug, members, workspaces, viewerId, canManage }: Props) {
  return (
    <section>
      <Band className={cn('grid', COLUMNS)}>
        <span>Name</span>
        <span>Email</span>
        <span>Role</span>
        <span>Sees</span>
        <span className="text-right">Actions</span>
      </Band>

      {members.map((member) => {
        const self = member.user.id === viewerId;

        return (
          <div
            key={member.id}
            className={cn(
              'grid h-row items-center gap-3 border-b px-4 hover:bg-background',
              COLUMNS,
            )}
          >
            <span className="flex min-w-0 items-center gap-2">
              <MemberAvatar user={member.user} />
              <span className="truncate">{member.user.display_name}</span>
              {self ? <Badge variant="secondary">you</Badge> : null}
            </span>

            <span className="truncate text-muted-foreground">{member.user.email}</span>

            {canManage ? (
              <RolePicker slug={slug} member={member} />
            ) : (
              <span className="capitalize text-muted-foreground">{member.role}</span>
            )}

            <Access slug={slug} member={member} workspaces={workspaces} canManage={canManage} />

            {canManage || self ? <Remove slug={slug} member={member} self={self} /> : <span />}
          </div>
        );
      })}
    </section>
  );
}
