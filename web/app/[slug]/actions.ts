'use server';

import { revalidatePath } from 'next/cache';
import { redirect } from 'next/navigation';

import { idle, type FormState } from '@/lib/form';
import { write } from '@/lib/server-api';

function field(form: FormData, name: string): string {
  return String(form.get(name) ?? '');
}

async function run(
  slug: string,
  path: string,
  method: 'POST' | 'PATCH' | 'DELETE',
  body?: unknown,
): Promise<FormState> {
  const result = await write(path, method, body);
  if (!result.ok) return { error: result.error.message };

  revalidatePath(`/${slug}`);
  return idle;
}

export async function createInvite(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  const email = field(form, 'email').trim();

  const state = await run(slug, `/orgs/${slug}/invites`, 'POST', {
    role: field(form, 'role') || 'member',
    email,
  });

  // An address means it was emailed, which the form says out loud.
  return state.error || !email ? state : { error: null, sent: email };
}

export async function revokeInvite(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  return run(slug, `/orgs/${slug}/invites/${field(form, 'id')}/revoke`, 'POST');
}

export async function setRole(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  return run(slug, `/orgs/${slug}/members/${field(form, 'id')}`, 'PATCH', {
    role: field(form, 'role'),
  });
}

export async function removeMember(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  const state = await run(slug, `/orgs/${slug}/members/${field(form, 'id')}`, 'DELETE');

  // Leaving means this organisation is no longer yours to look at.
  if (!state.error && field(form, 'self') === 'true') redirect('/');
  return state;
}

export async function createWorkspace(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  return run(slug, `/orgs/${slug}/workspaces`, 'POST', {
    name: field(form, 'name'),
    key: field(form, 'key'),
  });
}

export async function createTask(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  const key = field(form, 'workspace');

  return run(slug, `/orgs/${slug}/workspaces/${key}/tasks`, 'POST', {
    title: field(form, 'title'),
    parent_key: field(form, 'parent') || null,
  });
}

export async function moveTask(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  const key = field(form, 'workspace');

  return run(slug, `/orgs/${slug}/workspaces/${key}/tasks/${field(form, 'task')}/state`, 'POST', {
    state_id: field(form, 'state'),
  });
}

export async function assignTask(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  const key = field(form, 'workspace');
  // The select needs a real value for the empty option, so it sends "none".
  const member = field(form, 'member');

  return run(
    slug,
    `/orgs/${slug}/workspaces/${key}/tasks/${field(form, 'task')}/assignee`,
    'POST',
    { assignee_id: member && member !== 'none' ? member : null },
  );
}
