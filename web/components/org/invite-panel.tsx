'use client';

import { useActionState, useEffect, useRef, useState } from 'react';
import { toast } from 'sonner';

import { createInvite, revokeInvite } from '@/app/[slug]/actions';
import { RoleSelect } from '@/components/org/role-select';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { idle } from '@/lib/form';
import type { Invite, OrgRole } from '@/lib/types';

const INVITABLE: OrgRole[] = ['admin', 'member', 'guest'];

function CopyCode({ code }: { code: string }) {
  const [copied, setCopied] = useState(false);

  return (
    <button
      type="button"
      className="tabular text-left hover:text-ring"
      onClick={() => {
        navigator.clipboard.writeText(code);
        setCopied(true);
        setTimeout(() => setCopied(false), 1200);
      }}
    >
      {copied ? 'copied' : code}
    </button>
  );
}

function Revoke({ slug, id }: { slug: string; id: string }) {
  const [, dispatch] = useActionState(revokeInvite, idle);

  return (
    <form action={dispatch}>
      <input type="hidden" name="slug" value={slug} />
      <input type="hidden" name="id" value={id} />
      <Button variant="ghost" size="sm" type="submit">
        Revoke
      </Button>
    </form>
  );
}

function NewInvite({ slug }: { slug: string }) {
  const [state, dispatch] = useActionState(createInvite, idle);
  const form = useRef<HTMLFormElement>(null);

  useEffect(() => {
    if (state.sent) {
      toast.success(`Invite sent to ${state.sent}`);
      form.current?.reset();
    }
  }, [state]);

  return (
    <form ref={form} action={dispatch} className="flex flex-wrap items-center gap-1.5">
      <input type="hidden" name="slug" value={slug} />
      <Input
        name="email"
        type="email"
        placeholder="Email, or leave blank for a shareable code"
        className="h-7 w-65"
      />
      <RoleSelect name="role" value="member" options={INVITABLE} />
      <Button size="sm" type="submit">
        Invite
      </Button>
      {state.error ? <span className="text-destructive">{state.error}</span> : null}
    </form>
  );
}

export function InvitePanel({ slug, invites }: { slug: string; invites: Invite[] }) {
  const live = invites.filter((invite) => invite.is_usable);

  return (
    <section className="rounded-lg border bg-card">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b px-3 py-2">
        <span className="text-xs tracking-widest text-muted-foreground uppercase">Invites</span>
        <NewInvite slug={slug} />
      </div>

      {live.length === 0 ? (
        <p className="px-3 py-4 text-muted-foreground">
          No live invites. Send one by email, or make a code and read it out.
        </p>
      ) : (
        live.map((invite) => (
          <div
            key={invite.id}
            className="flex h-row items-center justify-between gap-3 border-b px-3 last:border-0"
          >
            <span className="flex min-w-0 items-center gap-2">
              <CopyCode code={invite.code} />
              {invite.email ? (
                <span className="truncate text-muted-foreground">sent to {invite.email}</span>
              ) : null}
            </span>

            <span className="flex shrink-0 items-center gap-3 text-muted-foreground">
              <Badge variant="secondary" className="capitalize">
                {invite.role}
              </Badge>
              <span className="tabular">
                {invite.use_count}/{invite.max_uses}
              </span>
              <Revoke slug={slug} id={invite.id} />
            </span>
          </div>
        ))
      )}
    </section>
  );
}
