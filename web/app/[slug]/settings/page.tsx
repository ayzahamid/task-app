import { PageHeader } from '@/components/shell/page-header';
import { OrgSettings } from '@/components/org/org-settings';
import { read } from '@/lib/server-api';
import { requireMembership } from '@/lib/session';
import type { Member, Workspace } from '@/lib/types';

export const metadata = { title: 'Organisation settings' };

export default async function SettingsPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const { membership } = await requireMembership(slug);
  const canManage = membership.role === 'owner' || membership.role === 'admin';

  const [members, workspaces] = await Promise.all([
    read<Member[]>(`/orgs/${slug}/members`),
    read<Workspace[]>(`/orgs/${slug}/workspaces`),
  ]);
  if (!members || !workspaces) throw new Error(`Could not load ${slug}`);

  return (
    <>
      <PageHeader title="Settings" meta={membership.org.name} />

      <div className="min-h-0 flex-1 overflow-y-auto">
        <OrgSettings
          org={membership.org}
          canManage={canManage}
          memberCount={members.length}
          workspaceCount={workspaces.length}
        />
      </div>
    </>
  );
}
