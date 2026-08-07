import { cookies, headers } from 'next/headers';

const origin = process.env.API_ORIGIN ?? 'http://localhost:8000';
const CSRF_COOKIE = 'taskapp_csrf';

export type ApiError = { code: string; message: string; field?: string };
export type Result<T> = { ok: true; data: T } | { ok: false; error: ApiError };

type Jar = Awaited<ReturnType<typeof cookies>>;

type ParsedCookie = {
  name: string;
  value: string;
  options: Record<string, unknown>;
};

function parseSetCookie(raw: string): ParsedCookie {
  const [pair, ...attributes] = raw.split(';');
  const split = (pair ?? '').indexOf('=');
  const options: Record<string, unknown> = { path: '/' };

  for (const attribute of attributes) {
    const [key, value] = attribute.split('=');
    switch (key?.trim().toLowerCase()) {
      case 'max-age':
        options.maxAge = Number(value);
        break;
      case 'path':
        options.path = value?.trim();
        break;
      case 'samesite':
        options.sameSite = value?.trim().toLowerCase();
        break;
      case 'expires':
        options.expires = new Date(value ?? '');
        break;
      case 'httponly':
        options.httpOnly = true;
        break;
      case 'secure':
        options.secure = true;
        break;
    }
  }

  return {
    name: (pair ?? '').slice(0, split).trim(),
    value: (pair ?? '').slice(split + 1).trim(),
    options,
  };
}

/**
 * Who the browser is, passed on to Django.
 *
 * Every request to the API leaves from this server, so without this Django
 * sees one address for everybody and anything it counts per caller becomes one
 * shared bucket. Django only believes this from an address it was told to
 * trust.
 */
async function forwardedFor(): Promise<Record<string, string>> {
  const incoming = await headers();
  const chain = incoming.get('x-forwarded-for');

  return chain ? { 'x-forwarded-for': chain } : {};
}

function headerFrom(jar: Jar): string {
  return jar
    .getAll()
    .map((cookie) => `${cookie.name}=${cookie.value}`)
    .join('; ');
}

/** Django owns the session, so whatever it sets has to reach the browser. */
function forwardCookies(response: Response, jar: Jar): ParsedCookie[] {
  const parsed = response.headers.getSetCookie().map(parseSetCookie);
  for (const cookie of parsed) {
    jar.set(cookie.name, cookie.value, cookie.options);
  }
  return parsed;
}

async function errorFrom(response: Response): Promise<ApiError> {
  const body = await response.json().catch(() => null);

  if (body && typeof body.message === 'string') {
    return body as ApiError;
  }
  // Ninja reports schema failures in its own shape.
  if (body && Array.isArray(body.detail)) {
    const first = body.detail[0];
    return {
      code: 'invalid',
      message: first?.msg ?? 'That request was not valid.',
      field: first?.loc?.at(-1),
    };
  }
  return { code: 'unavailable', message: 'Something went wrong. Try again.' };
}

/**
 * A read during server rendering. Cookies go out, nothing comes back.
 *
 * Null means the caller may not have it, which a page turns into a 404. A
 * server fault throws instead, because rendering an empty page over a broken
 * backend tells the reader their data is gone when it is not.
 */
export async function read<T>(path: string): Promise<T | null> {
  const jar = await cookies();
  const response = await fetch(`${origin}/api${path}`, {
    headers: { cookie: headerFrom(jar), ...(await forwardedFor()) },
    cache: 'no-store',
  });

  if (response.ok) return (await response.json()) as T;
  if (response.status >= 500) {
    throw new Error(`The API failed on ${path} with ${response.status}`);
  }
  return null;
}

/**
 * Fetch a CSRF token, and the cookie that has to accompany it.
 *
 * Django checks the header against the cookie, so both halves have to come
 * from the same exchange. If the browser already has one, that pair is reused.
 */
async function primeCsrf(jar: Jar): Promise<{ token: string; cookie: string }> {
  const base = headerFrom(jar);
  const existing = jar.get(CSRF_COOKIE)?.value;
  if (existing) {
    return { token: existing, cookie: base };
  }

  const response = await fetch(`${origin}/api/auth/csrf`, {
    headers: { cookie: base },
    cache: 'no-store',
  });
  const { token } = (await response.json()) as { token: string };
  const issued = forwardCookies(response, jar).find((c) => c.name === CSRF_COOKIE);
  const pair = `${CSRF_COOKIE}=${issued?.value ?? token}`;

  return { token, cookie: base ? `${base}; ${pair}` : pair };
}

/** A write from a server action. */
export async function write<T>(
  path: string,
  method: 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  body?: unknown,
): Promise<Result<T>> {
  const jar = await cookies();
  const csrf = await primeCsrf(jar);

  const response = await fetch(`${origin}/api${path}`, {
    method,
    headers: {
      'content-type': 'application/json',
      'x-csrftoken': csrf.token,
      cookie: csrf.cookie,
      ...(await forwardedFor()),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: 'no-store',
  });

  forwardCookies(response, jar);

  if (!response.ok) {
    return { ok: false, error: await errorFrom(response) };
  }
  if (response.status === 204) {
    return { ok: true, data: undefined as T };
  }
  return { ok: true, data: (await response.json()) as T };
}
