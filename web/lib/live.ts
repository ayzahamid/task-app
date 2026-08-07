'use client';

import { useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';

/**
 * Where the socket lives.
 *
 * Set NEXT_PUBLIC_WS_URL when the API answers on a different host than the
 * pages do, which is how the containers run locally. Behind one domain, which
 * is how this would be deployed, leaving it unset is correct: the socket goes
 * to /ws on whatever origin the page came from and picks up wss over https
 * without anything to configure.
 */
export function socketOrigin(): string {
  if (process.env.NEXT_PUBLIC_WS_URL) return process.env.NEXT_PUBLIC_WS_URL;

  const scheme = window.location.protocol === 'https:' ? 'wss' : 'ws';
  return `${scheme}://${window.location.host}/ws`;
}

// Sent by the server when it will not have us. Reconnecting would just be
// turned away again, so we stop.
const REFUSED = [4401, 4403];

// Several changes often land together, one per field a form saved. Waiting a
// moment turns that into one refresh instead of four.
const SETTLE = 250;

// Backing off rather than hammering, and never waiting so long that a tab left
// open overnight comes back stale.
const FIRST_RETRY = 1000;
const LONGEST_RETRY = 15000;

export type Change = {
  type: 'changed';
  scope: 'tasks' | 'comments' | 'workflow' | 'people';
  task: string | null;
  actor: string | null;
};

/**
 * Watch a workspace and pull the page forward when somebody else changes it.
 *
 * The message only says that something moved. What it moved to comes from the
 * server on the refresh that follows, through the same code that drew the page
 * to begin with, so there is never a second copy of a task to keep in step.
 */
export function useWorkspaceLive(slug: string, workspace: string, viewerId: string) {
  const router = useRouter();
  const [connected, setConnected] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    let socket: WebSocket | null = null;
    let retry: ReturnType<typeof setTimeout> | null = null;
    let wait = FIRST_RETRY;
    let stopped = false;

    const refresh = () => {
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => router.refresh(), SETTLE);
    };

    const connect = () => {
      if (stopped) return;
      socket = new WebSocket(`${socketOrigin()}/orgs/${slug}/workspaces/${workspace}`);

      socket.onopen = () => {
        setConnected(true);
        // A dropped connection misses whatever happened while it was down, so
        // coming back is itself a reason to catch up.
        if (wait !== FIRST_RETRY) refresh();
        wait = FIRST_RETRY;
      };

      socket.onmessage = (event) => {
        const change = JSON.parse(event.data) as Change | { type: 'ready' };
        if (change.type !== 'changed') return;

        // Whoever made the change already saw the result of it. Refreshing
        // them again would only cost a round trip.
        if (change.actor === viewerId) return;
        refresh();
      };

      socket.onclose = (event) => {
        setConnected(false);
        if (stopped || REFUSED.includes(event.code)) return;

        retry = setTimeout(connect, wait);
        wait = Math.min(wait * 2, LONGEST_RETRY);
      };
    };

    connect();

    return () => {
      stopped = true;
      if (retry) clearTimeout(retry);
      if (timer.current) clearTimeout(timer.current);
      // 1000 is a normal close, so the server does not log it as a fault.
      socket?.close(1000);
    };
  }, [slug, workspace, viewerId, router]);

  return connected;
}
