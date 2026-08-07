'use client';

import { useActionState } from 'react';

import { signIn } from '@/app/(auth)/actions';
import { AuthShell, FormError, Submit } from '@/components/auth/shell';
import { TextField } from '@/components/form/text-field';
import { fieldError, idle } from '@/lib/form';

export function SignInForm() {
  const [state, dispatch] = useActionState(signIn, idle);

  return (
    <AuthShell
      title="Sign in"
      intro="Pick up where your team left off."
      footer={{ text: 'No account?', linkLabel: 'Create one', href: '/sign-up' }}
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
        <TextField
          label="Password"
          name="password"
          type="password"
          autoComplete="current-password"
          required
          error={fieldError(state, 'password')}
        />
        <FormError state={state} />
        <Submit label="Sign in" />
      </form>
    </AuthShell>
  );
}
