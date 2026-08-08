'use client';

import Link from 'next/link';
import { useActionState } from 'react';

import { signIn } from '@/app/(auth)/actions';
import { AuthShell, FormError, Submit } from '@/components/auth/shell';
import { TextField } from '@/components/form/text-field';
import { fieldError, fieldValue, idle } from '@/lib/form';

export function SignInForm({ inviteCode }: { inviteCode?: string }) {
  const [state, dispatch] = useActionState(signIn, idle);

  return (
    <AuthShell
      title="Sign in"
      intro={
        inviteCode
          ? 'Sign in and you will land on the invitation waiting for you.'
          : 'Pick up where your team left off.'
      }
      footer={{
        text: 'No account?',
        linkLabel: 'Create one',
        href: inviteCode ? `/sign-up?code=${encodeURIComponent(inviteCode)}` : '/sign-up',
      }}
    >
      <form action={dispatch} className="space-y-4">
        {inviteCode ? <input type="hidden" name="code" value={inviteCode} /> : null}
        <TextField
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          defaultValue={fieldValue(state, 'email')}
          required
          error={fieldError(state, 'email')}
        />
        <TextField
          label="Password"
          name="password"
          type="password"
          autoComplete="current-password"
          defaultValue={fieldValue(state, 'password')}
          required
          error={fieldError(state, 'password')}
          action={
            <Link
              href="/forgot"
              className="text-muted-foreground underline underline-offset-4 hover:text-foreground"
            >
              Forgot it?
            </Link>
          }
        />
        <FormError state={state} />
        <Submit label="Sign in" />
      </form>
    </AuthShell>
  );
}
