'use server';

import { redirect } from 'next/navigation';

import type { FormState } from '@/lib/form';
import { read, write } from '@/lib/server-api';
import type { Session, Workspace } from '@/lib/types';

function text(form: FormData, name: string): string {
  return String(form.get(name) ?? '').trim();
}

async function landingFor(session: Session): Promise<string> {
  const first = session.memberships[0];
  if (!first) return '/join';

  // Straight to a workspace. Going via the organisation page only to be
  // redirected again means a blank frame while the next route compiles.
  const slug = first.org.slug;
  const workspaces = await read<Workspace[]>(`/orgs/${slug}/workspaces`);

  return workspaces?.[0] ? `/${slug}/${workspaces[0].key}` : `/${slug}`;
}

async function enter(path: string, body: unknown): Promise<FormState> {
  const result = await write<Session>(path, 'POST', body);
  if (!result.ok) return { error: result.error.message, field: result.error.field };

  redirect(await landingFor(result.data));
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

export async function requestReset(_: FormState, form: FormData): Promise<FormState> {
  const email = text(form, 'email');
  const result = await write('/auth/forgot', 'POST', { email });

  if (!result.ok) return { error: result.error.message, field: result.error.field };

  // Accepted either way. The API does not say whether the address is
  // registered, and neither does this.
  return { error: null, sent: email };
}

export async function resetPassword(_: FormState, form: FormData): Promise<FormState> {
  return enter('/auth/reset', {
    token: text(form, 'token'),
    password: String(form.get('password') ?? ''),
  });
}
