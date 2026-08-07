import { JoinForm } from '@/components/auth/join-form';
import { requireSession } from '@/lib/session';

export const metadata = { title: 'Join an organisation' };

export default async function JoinPage({
  searchParams,
}: {
  searchParams: Promise<{ code?: string }>;
}) {
  await requireSession();
  const { code } = await searchParams;

  // Invite emails link straight here with the code already filled in.
  return <JoinForm presetCode={code} />;
}
