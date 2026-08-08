'use server';

import { redirect } from 'next/navigation';

import type { FormState } from '@/lib/form';
import { read, write } from '@/lib/server-api';
import type { Joined, Session, Workspace } from '@/lib/types';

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

/**
 * Sign somebody in or up, then send them where they were going.
 *
 * An invite code travels through the form when they arrived from an invite
 * link. It goes back to the join page rather than being redeemed here, so they
 * see which organisation they are about to join and the page can explain a code
 * that turns out to be expired or addressed to somebody else.
 */
async function enter(path: string, body: unknown, inviteCode = ''): Promise<FormState> {
  const result = await write<Session>(path, 'POST', body);
  if (!result.ok) return { error: result.error.message, field: result.error.field };

  redirect(
    inviteCode ? `/join?code=${encodeURIComponent(inviteCode)}` : await landingFor(result.data),
  );
}

export async function signUp(_: FormState, form: FormData): Promise<FormState> {
  const email = text(form, 'email');
  const password = String(form.get('password') ?? '');
  const display_name = text(form, 'display_name');
  const org_name = text(form, 'org_name');

  const result = await write<Session>('/auth/register', 'POST', {
    email,
    password,
    display_name,
    org_name,
  });

  if (!result.ok) {
    return {
      error: result.error.message,
      field: result.error.field,
      values: { email, password, display_name, org_name },
    };
  }

  redirect(await landingFor(result.data));
}

export async function signIn(_: FormState, form: FormData): Promise<FormState> {
  const email = text(form, 'email');
  const password = String(form.get('password') ?? '');

  const result = await write<Session>('/auth/login', 'POST', { email, password });

  if (!result.ok) {
    return {
      error: result.error.message,
      field: result.error.field,
      values: { email, password },
    };
  }

  const inviteCode = text(form, 'code');
  redirect(
    inviteCode ? `/join?code=${encodeURIComponent(inviteCode)}` : await landingFor(result.data),
  );
}

export async function joinOrg(_: FormState, form: FormData): Promise<FormState> {
  const result = await write<Joined>('/auth/join', 'POST', { code: text(form, 'code') });
  if (!result.ok) return { error: result.error.message, field: result.error.field };

  // Into the organisation they were invited to, not whichever one their
  // membership list happens to return first.
  const slug = result.data.joined_slug;
  const workspaces = await read<Workspace[]>(`/orgs/${slug}/workspaces`);

  redirect(workspaces?.[0] ? `/${slug}/${workspaces[0].key}` : `/${slug}`);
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
