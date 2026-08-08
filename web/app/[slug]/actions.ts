'use server';

import { revalidatePath } from 'next/cache';
import { redirect } from 'next/navigation';

import type { FormState } from '@/lib/form';
import { write } from '@/lib/server-api';

function field(form: FormData, name: string): string {
  return String(form.get(name) ?? '');
}

function formValues(form: FormData): Record<string, string> {
  const values: Record<string, string> = {};
  for (const [key, value] of form.entries()) {
    if (typeof value === 'string') {
      values[key] = value;
    }
  }
  return values;
}

async function run(
  slug: string,
  path: string,
  method: 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  body?: unknown,
  form?: FormData,
): Promise<FormState> {
  const result = await write(path, method, body);
  if (!result.ok) {
    return { error: result.error.message, field: result.error.field, values: form ? formValues(form) : undefined };
  }

  // 'layout' rather than the bare path. Without it only /acme itself is
  // refreshed, and every page that actually shows this data lives underneath
  // it, so the write would land and the screen would not move.
  revalidatePath(`/${slug}`, 'layout');
  return { error: null, saved: true };
}

export async function createInvite(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  const email = field(form, 'email').trim();
  const restricted = field(form, 'restricted') === 'true';

  const state = await run(slug, `/orgs/${slug}/invites`, 'POST', {
    role: field(form, 'role') || 'member',
    email,
    restricted,
    // Only the ticked boxes come through, and only when limiting is on.
    workspace_keys: restricted ? form.getAll('workspaces').map(String) : [],
  }, form);

  // An address means it was emailed, which the form says out loud.
  return state.error || !email ? state : { error: null, sent: email };
}

export async function revokeInvite(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  return run(slug, `/orgs/${slug}/invites/${field(form, 'id')}/revoke`, 'POST', undefined, form);
}

export async function setRole(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  return run(slug, `/orgs/${slug}/members/${field(form, 'id')}`, 'PATCH', {
    role: field(form, 'role'),
  }, form);
}

export async function removeMember(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  const state = await run(slug, `/orgs/${slug}/members/${field(form, 'id')}`, 'DELETE', undefined, form);

  // Leaving means this organisation is no longer yours to look at.
  if (!state.error && field(form, 'self') === 'true') redirect('/');
  return state;
}

export async function createWorkspace(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  return run(slug, `/orgs/${slug}/workspaces`, 'POST', {
    name: field(form, 'name'),
    key: field(form, 'key'),
  }, form);
}

export async function createTask(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  const key = field(form, 'workspace');

  return run(slug, `/orgs/${slug}/workspaces/${key}/tasks`, 'POST', {
    title: field(form, 'title'),
    parent_key: field(form, 'parent') || null,
  }, form);
}

export async function moveTask(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  const key = field(form, 'workspace');

  return run(
    slug,
    `/orgs/${slug}/workspaces/${key}/tasks/${field(form, 'task')}/state`,
    'POST',
    {
      state_id: field(form, 'state'),
    },
    form,
  );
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
    form,
  );
}

function optionalDate(form: FormData, name: string): string | null {
  return field(form, name).trim() || null;
}

export async function saveTask(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  const key = field(form, 'workspace');
  const task = field(form, 'task');
  const base = `/orgs/${slug}/workspaces/${key}/tasks`;

  const body = {
    title: field(form, 'title'),
    description: field(form, 'description'),
    priority: Number(field(form, 'priority') || 2),
    start_date: optionalDate(form, 'start_date'),
    due_date: optionalDate(form, 'due_date'),
  };

  // One dialog does both jobs. A key in the form means it already exists.
  if (task) {
    const saved = await run(slug, `${base}/${task}`, 'PATCH', {
      ...body,
      clear_dates: !body.start_date && !body.due_date,
    }, form);
    if (saved.error) return saved;

    return run(slug, `${base}/${task}/assignee`, 'POST', {
      assignee_id: assigneeOf(form),
    }, form);
  }

  return run(slug, base, 'POST', {
    ...body,
    parent_key: field(form, 'parent') || null,
    assignee_id: assigneeOf(form),
    state_id: field(form, 'state') || null,
  }, form);
}

function assigneeOf(form: FormData): string | null {
  const member = field(form, 'member');
  return member && member !== 'none' ? member : null;
}

export async function deleteTask(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  const key = field(form, 'workspace');
  const promote = field(form, 'promote') === 'true';

  return run(
    slug,
    `/orgs/${slug}/workspaces/${key}/tasks/${field(form, 'task')}?promote_children=${promote}`,
    'DELETE',
    undefined,
    form,
  );
}

function commentPath(form: FormData): string {
  const slug = field(form, 'slug');
  const key = field(form, 'workspace');
  return `/orgs/${slug}/workspaces/${key}/tasks/${field(form, 'task')}/comments`;
}

export async function postComment(_: FormState, form: FormData): Promise<FormState> {
  return run(field(form, 'slug'), commentPath(form), 'POST', {
    body: field(form, 'body'),
  }, form);
}

export async function editComment(_: FormState, form: FormData): Promise<FormState> {
  return run(field(form, 'slug'), `${commentPath(form)}/${field(form, 'comment')}`, 'PATCH', {
    body: field(form, 'body'),
  }, form);
}

export async function deleteComment(_: FormState, form: FormData): Promise<FormState> {
  return run(field(form, 'slug'), `${commentPath(form)}/${field(form, 'comment')}`, 'DELETE', undefined, form);
}

function workflowPath(form: FormData): string {
  const slug = field(form, 'slug');
  return `/orgs/${slug}/workspaces/${field(form, 'workspace')}`;
}

export async function addState(_: FormState, form: FormData): Promise<FormState> {
  return run(field(form, 'slug'), `${workflowPath(form)}/states`, 'POST', {
    name: field(form, 'name'),
    kind: field(form, 'kind') || 'backlog',
    color: field(form, 'color') || '#8b98a9',
  }, form);
}

export async function updateState(_: FormState, form: FormData): Promise<FormState> {
  const body: Record<string, string> = {};
  for (const name of ['name', 'kind', 'color']) {
    const value = field(form, name);
    if (value) body[name] = value;
  }

  return run(
    field(form, 'slug'),
    `${workflowPath(form)}/states/${field(form, 'state')}`,
    'PATCH',
    body,
    form,
  );
}

export async function removeState(_: FormState, form: FormData): Promise<FormState> {
  return run(
    field(form, 'slug'),
    `${workflowPath(form)}/states/${field(form, 'state')}`,
    'DELETE',
    undefined,
    form,
  );
}

export async function setMove(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  const base = workflowPath(form);
  const existing = field(form, 'transition');

  // A transition either exists or it does not, so the id decides the verb.
  if (existing) {
    return run(slug, `${base}/transitions/${existing}`, 'DELETE', undefined, form);
  }

  return run(slug, `${base}/transitions`, 'POST', {
    from_state_id: field(form, 'from'),
    to_state_id: field(form, 'to'),
  }, form);
}

export async function setAccess(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  const restricted = field(form, 'restricted') === 'true';

  return run(slug, `/orgs/${slug}/members/${field(form, 'id')}/access`, 'PUT', {
    restricted,
    workspace_keys: restricted ? form.getAll('workspaces').map(String) : [],
  }, form);
}

export async function renameOrg(_: FormState, form: FormData): Promise<FormState> {
  const slug = field(form, 'slug');
  return run(slug, `/orgs/${slug}`, 'PATCH', { name: field(form, 'name') }, form);
}
