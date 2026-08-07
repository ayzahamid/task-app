import { InvitePanel } from '@/components/org/invite-panel';
import { MemberList } from '@/components/org/member-list';
import { PageHeader } from '@/components/shell/page-header';
import { read } from '@/lib/server-api';
import { requireMembership } from '@/lib/session';
import type { Invite, Member, Workspace } from '@/lib/types';

export const metadata = { title: 'People' };

export default async function PeoplePage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const { session, membership } = await requireMembership(slug);
  const canManage = membership.role === 'owner' || membership.role === 'admin';

  const [members, invites, workspaces] = await Promise.all([
    read<Member[]>(`/orgs/${slug}/members`),
    canManage ? read<Invite[]>(`/orgs/${slug}/invites`) : Promise.resolve([]),
    read<Workspace[]>(`/orgs/${slug}/workspaces`),
  ]);
  if (!members || !invites || !workspaces) {
    throw new Error(`Could not load the people in ${slug}`);
  }

  return (
    <>
      <PageHeader title="People" meta={`${members.length} in ${membership.org.name}`} />

      <div className="min-h-0 flex-1 overflow-y-auto">
        <MemberList
          slug={slug}
          members={members}
          workspaces={workspaces}
          viewerId={session.user.id}
          canManage={canManage}
        />
        {canManage ? (
          <InvitePanel slug={slug} invites={invites} workspaces={workspaces} />
        ) : null}
      </div>
    </>
  );
}
