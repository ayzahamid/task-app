'use client';

import { useActionState } from 'react';

import { signUp } from '@/app/(auth)/actions';
import { AuthShell, FormError, Submit } from '@/components/auth/shell';
import { TextField } from '@/components/form/text-field';
import { fieldError, fieldValue, idle } from '@/lib/form';

export function SignUpForm({ inviteCode }: { inviteCode?: string }) {
  const [state, dispatch] = useActionState(signUp, idle);

  return (
    <AuthShell
      title="Create an account"
      intro={
        inviteCode
          ? 'Your account starts its own organisation. The invitation is next, and you keep both.'
          : 'Signing up starts an organisation. You can invite people after.'
      }
      footer={{
        text: 'Already have one?',
        linkLabel: 'Sign in',
        href: inviteCode ? `/sign-in?code=${encodeURIComponent(inviteCode)}` : '/sign-in',
      }}
    >
      <form action={dispatch} className="space-y-4">
        {inviteCode ? <input type="hidden" name="code" value={inviteCode} /> : null}
        <TextField
          label="Organisation"
          name="org_name"
          placeholder="Acme"
          defaultValue={fieldValue(state, 'org_name')}
          required
          error={fieldError(state, 'org_name')}
        />
        <TextField
          label="Your name"
          name="display_name"
          autoComplete="name"
          placeholder="Ada Lovelace"
          defaultValue={fieldValue(state, 'display_name')}
          error={fieldError(state, 'display_name')}
        />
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
          autoComplete="new-password"
          defaultValue={fieldValue(state, 'password')}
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
