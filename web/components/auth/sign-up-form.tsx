'use client';

import { useActionState } from 'react';

import { signUp } from '@/app/(auth)/actions';
import { AuthShell, FormError, Submit } from '@/components/auth/shell';
import { TextField } from '@/components/form/text-field';
import { fieldError, idle } from '@/lib/form';

export function SignUpForm() {
  const [state, dispatch] = useActionState(signUp, idle);

  return (
    <AuthShell
      title="Create an account"
      intro="Signing up starts an organisation. You can invite people after."
      footer={{ text: 'Already have one?', linkLabel: 'Sign in', href: '/sign-in' }}
    >
      <form action={dispatch} className="space-y-4">
        <TextField
          label="Organisation"
          name="org_name"
          placeholder="Acme"
          required
          error={fieldError(state, 'org_name')}
        />
        <TextField
          label="Your name"
          name="display_name"
          autoComplete="name"
          placeholder="Ada Lovelace"
          error={fieldError(state, 'display_name')}
        />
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
          autoComplete="new-password"
          required
          hint="At least 10 characters."
          error={fieldError(state, 'password')}
        />
        <FormError state={state} />
        <Submit label="Create account" />
      </form>
    </AuthShell>
  );
}
