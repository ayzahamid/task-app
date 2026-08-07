'use server';

import { redirect } from 'next/navigation';

import type { FormState } from '@/lib/form';
import { write } from '@/lib/server-api';
import type { Session } from '@/lib/types';

function text(form: FormData, name: string): string {
  return String(form.get(name) ?? '').trim();
}

function landingFor(session: Session): string {
  const first = session.memberships[0];
  return first ? `/${first.org.slug}` : '/join';
}

async function enter(path: string, body: unknown): Promise<FormState> {
  const result = await write<Session>(path, 'POST', body);
  if (!result.ok) return { error: result.error.message, field: result.error.field };

  redirect(landingFor(result.data));
}

export async function signUp(_: FormState, form: FormData): Promise<FormState> {
  return enter('/auth/register', {
    email: text(form, 'email'),
    password: String(form.get('password') ?? ''),
    display_name: text(form, 'display_name'),
    org_name: text(form, 'org_name'),
  });
}

export async function signIn(_: FormState, form: FormData): Promise<FormState> {
  return enter('/auth/login', {
    email: text(form, 'email'),
    password: String(form.get('password') ?? ''),
  });
}

export async function joinOrg(_: FormState, form: FormData): Promise<FormState> {
  return enter('/auth/join', { code: text(form, 'code') });
}

export async function signOut(): Promise<void> {
  await write('/auth/logout', 'POST');
  redirect('/sign-in');
}
