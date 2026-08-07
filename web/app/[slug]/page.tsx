import { redirect } from 'next/navigation';

import { PageHeader } from '@/components/shell/page-header';
import { read } from '@/lib/server-api';
import { requireMembership } from '@/lib/session';
import type { Workspace } from '@/lib/types';

export default async function OrgHome({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const { membership } = await requireMembership(slug);

  const workspaces = await read<Workspace[]>(`/orgs/${slug}/workspaces`);
  if (!workspaces) throw new Error(`Could not load ${slug}`);

  // There is no organisation level view worth showing. Work happens in a
  // workspace, so go straight to one.
  if (workspaces.length > 0) redirect(`/${slug}/${workspaces[0]!.key}`);

  const canManage = membership.role === 'owner' || membership.role === 'admin';

  return (
    <>
      <PageHeader title={membership.org.name} />
      <div className="flex flex-1 items-center justify-center p-8">
        <div className="max-w-sm text-center">
          <p className="font-medium">No workspaces yet</p>
          <p className="mt-1 text-muted-foreground">
            {canManage
              ? 'A workspace holds tasks and owns its own workflow. Create one from the sidebar.'
              : 'An admin needs to create one before there is anywhere to put work.'}
          </p>
        </div>
      </div>
    </>
  );
}
