import { redirect } from 'next/navigation';

import { read } from '@/lib/server-api';
import type { Membership, Session } from '@/lib/types';

export async function currentSession(): Promise<Session | null> {
  return read<Session>('/auth/me');
}

export async function requireSession(): Promise<Session> {
  const session = await currentSession();
  if (!session) redirect('/sign-in');
  return session;
}

/** The session plus the membership for one organisation in the URL. */
export async function requireMembership(
  slug: string,
): Promise<{ session: Session; membership: Membership }> {
  const session = await requireSession();
  const membership = session.memberships.find((m) => m.org.slug === slug);

  // Being signed in says nothing about belonging here.
  if (!membership) redirect('/');
  return { session, membership };
}
