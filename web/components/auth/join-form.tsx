'use client';

import { useActionState } from 'react';

import { joinOrg } from '@/app/(auth)/actions';
import { AuthShell, FormError, Submit } from '@/components/auth/shell';
import { TextField } from '@/components/form/text-field';
import { fieldError, idle } from '@/lib/form';

export function JoinForm({ presetCode }: { presetCode?: string }) {
  const [state, dispatch] = useActionState(joinOrg, idle);

  return (
    <AuthShell
      title="Join an organisation"
      intro="Someone in the team can give you a code, or send you one by email."
      footer={{ text: 'Changed your mind?', linkLabel: 'Go back', href: '/' }}
    >
      <form action={dispatch} className="space-y-4">
        <TextField
          label="Invite code"
          name="code"
          placeholder="ACME-K7P2XM"
          defaultValue={presetCode}
          autoCapitalize="characters"
          className="tabular uppercase"
          required
          error={fieldError(state, 'code')}
        />
        <FormError state={state} />
        <Submit label="Join" />
      </form>
    </AuthShell>
  );
}
