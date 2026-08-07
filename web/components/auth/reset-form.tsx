'use client';

import { useActionState } from 'react';

import { resetPassword } from '@/app/(auth)/actions';
import { AuthShell, FormError, Submit } from '@/components/auth/shell';
import { TextField } from '@/components/form/text-field';
import { fieldError, idle } from '@/lib/form';

export function ResetForm({ token }: { token: string }) {
  const [state, dispatch] = useActionState(resetPassword, idle);
  const stale = fieldError(state, 'token');

  return (
    <AuthShell
      title="Set a new password"
      intro="Once this is saved you will be signed in here, and signed out everywhere else."
      footer={{
        text: 'Link no longer working?',
        linkLabel: 'Ask for another',
        href: '/forgot',
      }}
    >
      <form action={dispatch} className="space-y-4">
        <input type="hidden" name="token" value={token} />

        <TextField
          label="New password"
          name="password"
          type="password"
          autoComplete="new-password"
          required
          hint="At least 10 characters."
          error={fieldError(state, 'password')}
        />

        {stale ? (
          <p role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-destructive">
            {stale}
          </p>
        ) : (
          <FormError state={state} />
        )}

        <Submit label="Save and sign in" />
      </form>
    </AuthShell>
  );
}
