'use client';

import { useActionState, useEffect, useRef, useState } from 'react';
import { toast } from 'sonner';

import { createInvite, revokeInvite } from '@/app/[slug]/actions';
import { RoleSelect } from '@/components/org/role-select';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Band } from '@/components/shell/page-header';
import { Checkbox } from '@/components/ui/checkbox';
import { Input } from '@/components/ui/input';
import { idle } from '@/lib/form';
import type { Invite, OrgRole, Workspace } from '@/lib/types';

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

function NewInvite({ slug, workspaces }: { slug: string; workspaces: Workspace[] }) {
  const [state, dispatch] = useActionState(createInvite, idle);
  const [role, setRole] = useState<OrgRole>('member');
  const [restricted, setRestricted] = useState(false);
  const form = useRef<HTMLFormElement>(null);

  useEffect(() => {
    if (state.sent) {
      toast.success(`Invite sent to ${state.sent}`);
      form.current?.reset();
      setRestricted(false);
    }
  }, [state]);

  // An admin runs the organisation, so limiting one to part of it is a
  // contradiction the API refuses. Do not offer it here either.
  const canRestrict = role !== 'admin' && workspaces.length > 0;

  return (
    <form ref={form} action={dispatch} className="space-y-2 px-4 py-3">
      <input type="hidden" name="slug" value={slug} />
      <input type="hidden" name="restricted" value={String(restricted && canRestrict)} />

      <div className="flex flex-wrap items-center gap-1.5">
        <Input
          name="email"
          type="email"
          placeholder="Email, or leave blank for a shareable code"
          className="h-7 w-72"
        />
        <RoleSelect name="role" value={role} options={INVITABLE} onChange={setRole} />
        <Button size="sm" type="submit">
          Invite
        </Button>
        {state.error ? <span className="text-destructive">{state.error}</span> : null}
      </div>

      {canRestrict ? (
        <div className="space-y-2">
          <label className="flex items-center gap-2">
            <Checkbox
              checked={restricted}
              onCheckedChange={(next) => setRestricted(next === true)}
            />
            <span>Limit them to certain workspaces</span>
          </label>

          {restricted ? (
            <div className="flex flex-wrap items-center gap-3 pl-6">
              {workspaces.map((workspace) => (
                <label key={workspace.id} className="flex items-center gap-1.5">
                  <Checkbox name="workspaces" value={workspace.key} />
                  <span className="tabular text-muted-foreground">{workspace.key}</span>
                  <span>{workspace.name}</span>
                </label>
              ))}
            </div>
          ) : (
            <p className="pl-6 text-muted-foreground">
              They will see every workspace, including any made later.
            </p>
          )}
        </div>
      ) : null}
    </form>
  );
}

type Props = {
  slug: string;
  invites: Invite[];
  workspaces: Workspace[];
};

export function InvitePanel({ slug, invites, workspaces }: Props) {
  const live = invites.filter((invite) => invite.is_usable);

  return (
    <section>
      <Band>Invites</Band>

      <div className="border-b">
        <NewInvite slug={slug} workspaces={workspaces} />
      </div>

      {live.length === 0 ? (
        <p className="px-4 py-4 text-muted-foreground">
          No live invites. Send one by email, or make a code and read it out.
        </p>
      ) : (
        live.map((invite) => (
          <div
            key={invite.id}
            className="flex h-row items-center gap-3 border-b px-4 hover:bg-background"
          >
            <span className="flex min-w-0 items-center gap-2">
              <CopyCode code={invite.code} />
              {invite.email ? (
                <span className="truncate text-muted-foreground">sent to {invite.email}</span>
              ) : null}
            </span>

            <span className="ml-auto flex shrink-0 items-center gap-3 text-muted-foreground">
              {invite.restricted ? <Badge variant="secondary">limited</Badge> : null}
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
