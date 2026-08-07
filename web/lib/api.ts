// Server rendering talks to the container directly. The browser goes through
// the Next rewrite, which keeps everything on one origin.
const origin = process.env.API_ORIGIN ?? 'http://localhost:8000';

export async function fetchFromApi<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${origin}/api${path}`, {
    ...init,
    headers: { 'content-type': 'application/json', ...init?.headers },
    cache: 'no-store',
  });

  if (!response.ok) {
    throw new Error(`${init?.method ?? 'GET'} ${path} returned ${response.status}`);
  }

  return response.json() as Promise<T>;
}
