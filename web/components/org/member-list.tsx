'use client';

import { useActionState, useRef } from 'react';

import { removeMember, setRole } from '@/app/[slug]/actions';
import { MemberAvatar } from '@/components/org/member-avatar';
import { RoleSelect } from '@/components/org/role-select';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { idle } from '@/lib/form';
import type { Member, OrgRole } from '@/lib/types';

const ROLES: OrgRole[] = ['owner', 'admin', 'member', 'guest'];

function RolePicker({ slug, member }: { slug: string; member: Member }) {
  const [, dispatch] = useActionState(setRole, idle);
  const form = useRef<HTMLFormElement>(null);

  return (
    <form ref={form} action={dispatch}>
      <input type="hidden" name="slug" value={slug} />
      <input type="hidden" name="id" value={member.id} />
      <RoleSelect
        name="role"
        value={member.role}
        options={ROLES}
        onChange={() => form.current?.requestSubmit()}
      />
    </form>
  );
}

function Remove({ slug, member, self }: { slug: string; member: Member; self: boolean }) {
  const [, dispatch] = useActionState(removeMember, idle);

  return (
    <form action={dispatch}>
      <input type="hidden" name="slug" value={slug} />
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
  viewerId: string;
  canManage: boolean;
};

export function MemberList({ slug, members, viewerId, canManage }: Props) {
  return (
    <section className="rounded-lg border bg-card">
      <div className="border-b px-3 py-2 text-xs tracking-widest text-muted-foreground uppercase">
        People
      </div>

      {members.map((member) => {
        const self = member.user.id === viewerId;

        return (
          <div
            key={member.id}
            className="flex h-row items-center justify-between gap-3 border-b px-3 last:border-0"
          >
            <span className="flex min-w-0 items-center gap-2">
              <MemberAvatar user={member.user} />
              <span className="truncate">{member.user.display_name}</span>
              {self ? <Badge variant="secondary">you</Badge> : null}
            </span>

            <span className="flex shrink-0 items-center gap-2">
              <span className="hidden text-muted-foreground sm:inline">{member.user.email}</span>
              {canManage ? (
                <RolePicker slug={slug} member={member} />
              ) : (
                <span className="capitalize text-muted-foreground">{member.role}</span>
              )}
              {canManage || self ? <Remove slug={slug} member={member} self={self} /> : null}
            </span>
          </div>
        );
      })}
    </section>
  );
}
