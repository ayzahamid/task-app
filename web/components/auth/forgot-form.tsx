'use client';

import Link from 'next/link';
import { useActionState } from 'react';

import { requestReset } from '@/app/(auth)/actions';
import { AuthShell, FormError, Submit } from '@/components/auth/shell';
import { TextField } from '@/components/form/text-field';
import { fieldError, idle } from '@/lib/form';

export function ForgotForm() {
  const [state, dispatch] = useActionState(requestReset, idle);

  if (state.sent) {
    return (
      <AuthShell
        title="Check your email"
        intro={`If ${state.sent} has an account, a link to set a new password is on its way. It works once and lasts an hour.`}
        footer={{ text: 'Remembered it?', linkLabel: 'Sign in', href: '/sign-in' }}
      >
        <p className="text-muted-foreground">
          Nothing arrived? Check the spam folder, then{' '}
          <Link href="/forgot" className="text-foreground underline underline-offset-4">
            try again
          </Link>
          .
        </p>
      </AuthShell>
    );
  }

  return (
    <AuthShell
      title="Forgot your password"
      intro="Give us the address you signed up with and we will send a link to set a new one."
      footer={{ text: 'Remembered it?', linkLabel: 'Sign in', href: '/sign-in' }}
    >
      <form action={dispatch} className="space-y-4">
        <TextField
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          required
          error={fieldError(state, 'email')}
        />
        <FormError state={state} />
        <Submit label="Send the link" />
      </form>
    </AuthShell>
  );
}
