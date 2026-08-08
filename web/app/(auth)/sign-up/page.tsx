import { SignUpForm } from '@/components/auth/sign-up-form';

export const metadata = { title: 'Create an account' };

export default async function SignUpPage({
  searchParams,
}: {
  searchParams: Promise<{ code?: string }>;
}) {
  const { code } = await searchParams;

  return <SignUpForm inviteCode={code} />;
}
