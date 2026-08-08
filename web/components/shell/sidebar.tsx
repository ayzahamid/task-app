'use client';

import { Cog, Inbox, LoaderCircle, Plus, Users } from 'lucide-react';
import Link, { useLinkStatus } from 'next/link';
import { usePathname } from 'next/navigation';

import { signOut } from '@/app/(auth)/actions';
import { MemberAvatar } from '@/components/org/member-avatar';
import { OrgMark } from '@/components/shell/org-mark';
import { Button } from '@/components/ui/button';
import { NewWorkspaceDialog } from '@/components/workspace/new-workspace-dialog';
import type { Membership, User, Workspace } from '@/lib/types';
import { cn } from '@/lib/utils';

function SectionLabel({ children }: { children: React.ReactNode }) {
  return (
    <p className="px-3 pt-4 pb-1 text-[11px] font-medium tracking-wider text-muted-foreground uppercase">
      {children}
    </p>
  );
}

/** Swaps the icon for a spinner while this link's page is being fetched. */
function LinkIcon({ icon }: { icon: React.ReactNode }) {
  const { pending } = useLinkStatus();

  return (
    <span className="grid w-5 shrink-0 place-items-center [&_svg]:size-3.5">
      {pending ? <LoaderCircle className="animate-spin" /> : icon}
    </span>
  );
}

function NavLink({
  href,
  active,
  icon,
  children,
}: {
  href: string;
  active: boolean;
  icon: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <Link
      href={href}
      className={cn(
        'mx-2 flex h-7 items-center gap-2 rounded-md px-2',
        active
          ? 'bg-secondary font-medium text-foreground'
          : 'text-muted-foreground hover:bg-accent hover:text-foreground',
      )}
    >
      <LinkIcon icon={icon} />
      <span className="truncate">{children}</span>
    </Link>
  );
}

type Props = {
  membership: Membership;
  memberships: Membership[];
  workspaces: Workspace[];
  user: User;
  canManage: boolean;
};

/** The organisation, as a link when there is somewhere to go and plain when not. */
function OrgHeader({
  org,
  slug,
  workspaceCount,
  href,
}: {
  org: Membership['org'];
  slug: string;
  workspaceCount: number;
  href?: string;
}) {
  const body = (
    <>
      <OrgMark name={org.name} slug={slug} />
      <span className="min-w-0 flex-1">
        <span className="block truncate leading-tight font-medium">{org.name}</span>
        <span className="block truncate text-[11px] leading-tight text-muted-foreground">
          {workspaceCount === 1 ? '1 workspace' : `${workspaceCount} workspaces`}
        </span>
      </span>
    </>
  );

  const shell = 'flex h-12 shrink-0 items-center gap-2 border-b px-3';

  if (!href) return <div className={shell}>{body}</div>;

  return (
    <Link href={href} className={`${shell} hover:bg-accent`}>
      {body}
    </Link>
  );
}

export function Sidebar({ membership, memberships, workspaces, user, canManage }: Props) {
  const pathname = usePathname();
  const slug = membership.org.slug;
  // The organisation itself is the owner's. An admin runs the work inside it,
  // so they are not offered a page that would turn them away.
  const isOwner = membership.role === 'owner';
  const elsewhere = memberships.filter((other) => other.org.slug !== slug);

  return (
    <aside className="flex w-58 shrink-0 flex-col border-r bg-card">
      <OrgHeader
        org={membership.org}
        slug={slug}
        workspaceCount={workspaces.length}
        href={isOwner ? `/${slug}/settings` : undefined}
      />

      <nav className="min-h-0 flex-1 overflow-y-auto pb-4">
        <SectionLabel>Views</SectionLabel>
        <NavLink
          href={`/${slug}/my-tasks`}
          active={pathname === `/${slug}/my-tasks`}
          icon={<Inbox />}
        >
          My tasks
        </NavLink>

        <SectionLabel>Workspaces</SectionLabel>

        {workspaces.map((workspace) => (
          <NavLink
            key={workspace.id}
            href={`/${slug}/${workspace.key}`}
            active={pathname.startsWith(`/${slug}/${workspace.key}`)}
            icon={
              <span className="tabular text-[10px] text-muted-foreground">
                {workspace.key.slice(0, 3)}
              </span>
            }
          >
            {workspace.name}
          </NavLink>
        ))}

        {workspaces.length === 0 ? (
          <p className="px-5 py-1 text-muted-foreground">None yet.</p>
        ) : null}

        {canManage ? <NewWorkspaceDialog slug={slug} icon={<Plus />} /> : null}

        <SectionLabel>Organisation</SectionLabel>
        <NavLink
          href={`/${slug}/people`}
          active={pathname === `/${slug}/people`}
          icon={<Users />}
        >
          People
        </NavLink>
        {isOwner ? (
          <NavLink
            href={`/${slug}/settings`}
            active={pathname === `/${slug}/settings`}
            icon={<Cog />}
          >
            Settings
          </NavLink>
        ) : null}

        {elsewhere.length > 0 ? (
          <>
            <SectionLabel>Elsewhere</SectionLabel>
            {elsewhere.map((other) => (
              <NavLink
                key={other.id}
                href={`/${other.org.slug}`}
                active={false}
                icon={
                  <OrgMark
                    name={other.org.name}
                    slug={other.org.slug}
                    className="size-4 text-[8px]"
                  />
                }
              >
                {other.org.name}
              </NavLink>
            ))}
          </>
        ) : null}
      </nav>

      <div className="flex h-12 shrink-0 items-center gap-2 border-t px-3">
        <MemberAvatar user={user} />
        <span className="min-w-0 flex-1">
          <span className="block truncate leading-tight">{user.display_name}</span>
          <span className="block truncate text-[11px] leading-tight text-muted-foreground capitalize">
            {membership.role}
          </span>
        </span>
        <form action={signOut}>
          <Button variant="ghost" size="xs" type="submit">
            Sign out
          </Button>
        </form>
      </div>
    </aside>
  );
}
