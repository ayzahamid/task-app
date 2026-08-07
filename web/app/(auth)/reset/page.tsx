import { redirect } from 'next/navigation';

import { ResetForm } from '@/components/auth/reset-form';

export const metadata = { title: 'Set a new password' };

export default async function ResetPage({
  searchParams,
}: {
  searchParams: Promise<{ token?: string }>;
}) {
  const { token } = await searchParams;

  // Arriving without a token means the link was mangled, so start again.
  if (!token) redirect('/forgot');

  return <ResetForm token={token} />;
}
