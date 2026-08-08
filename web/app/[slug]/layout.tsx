import { Sidebar } from '@/components/shell/sidebar';
import { read } from '@/lib/server-api';
import { requireMembership } from '@/lib/session';
import type { Workspace } from '@/lib/types';

type Props = {
  children: React.ReactNode;
  params: Promise<{ slug: string }>;
};

export default async function OrgLayout({ children, params }: Props) {
  const { slug } = await params;
  const { session, membership } = await requireMembership(slug);

  const workspaces = await read<Workspace[]>(`/orgs/${slug}/workspaces`);
  if (!workspaces) throw new Error(`Could not load ${slug}`);

  return (
    <div className="flex h-full overflow-hidden">
      <Sidebar
        membership={membership}
        memberships={session.memberships}
        workspaces={workspaces}
        user={session.user}
        canManage={membership.role === 'owner' || membership.role === 'admin'}
      />
      <div className="flex min-w-0 flex-1 flex-col bg-card">{children}</div>
    </div>
  );
}
