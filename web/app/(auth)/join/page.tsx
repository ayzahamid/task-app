import { redirect } from 'next/navigation';

import { JoinForm } from '@/components/auth/join-form';
import { currentSession } from '@/lib/session';

export const metadata = { title: 'Join an organisation' };

export default async function JoinPage({
  searchParams,
}: {
  searchParams: Promise<{ code?: string }>;
}) {
  const { code } = await searchParams;

  // Somebody following an invite link is usually signed out. Sending them to
  // sign in without the code means going back to the email for it afterwards,
  // so it travels with them and comes back here.
  if (!(await currentSession())) {
    redirect(code ? `/sign-in?code=${encodeURIComponent(code)}` : '/sign-in');
  }

  return <JoinForm presetCode={code} />;
}
