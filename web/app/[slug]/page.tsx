import Link from 'next/link';

import { signOut } from '@/app/(auth)/actions';
import { InvitePanel } from '@/components/org/invite-panel';
import { MemberList } from '@/components/org/member-list';
import { WorkspaceList } from '@/components/workspace/workspace-list';
import { Badge } from '@/components/ui/badge';
import { Button, buttonVariants } from '@/components/ui/button';
import { read } from '@/lib/server-api';
import { requireMembership } from '@/lib/session';
import type { Invite, Member, Workspace } from '@/lib/types';

export default async function OrgPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const { session, membership } = await requireMembership(slug);
  const canManage = membership.role === 'owner' || membership.role === 'admin';

  const [workspaces, members, invites] = await Promise.all([
    read<Workspace[]>(`/orgs/${slug}/workspaces`),
    read<Member[]>(`/orgs/${slug}/members`),
    canManage ? read<Invite[]>(`/orgs/${slug}/invites`) : Promise.resolve([]),
  ]);

  // An empty list and a failed request look identical once rendered, so a
  // failure has to say so rather than quietly showing nothing.
  if (!workspaces || !members || !invites) {
    throw new Error(`Could not load ${membership.org.slug}`);
  }

  return (
    <main className="mx-auto max-w-3xl px-6 py-16">
      <header className="mb-8 flex items-baseline justify-between gap-4">
        <div className="min-w-0">
          <h1 className="truncate font-medium">{membership.org.name}</h1>
          <p className="flex items-center gap-2 text-muted-foreground">
            <span className="tabular">{membership.org.slug}</span>
            <Badge variant="secondary" className="capitalize">
              {membership.role}
            </Badge>
          </p>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <Link href="/join" className={buttonVariants({ variant: 'outline', size: 'sm' })}>
            Join another
          </Link>
          <form action={signOut}>
            <Button variant="ghost" size="sm" type="submit">
              Sign out
            </Button>
          </form>
        </div>
      </header>

      <div className="space-y-4">
        <WorkspaceList slug={slug} workspaces={workspaces} canManage={canManage} />
        <MemberList
          slug={slug}
          members={members}
          viewerId={session.user.id}
          canManage={canManage}
        />
        {canManage ? <InvitePanel slug={slug} invites={invites} /> : null}
      </div>

    </main>
  );
}
