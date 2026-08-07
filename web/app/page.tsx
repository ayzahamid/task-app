import { redirect } from 'next/navigation';

import { currentSession } from '@/lib/session';

export default async function Home() {
  const session = await currentSession();
  if (!session) redirect('/sign-in');

  const first = session.memberships[0];
  // Signed in but belonging nowhere, which happens after leaving the last one.
  if (!first) redirect('/join');

  redirect(`/${first.org.slug}`);
}
