'use client';

import { useEffect, useState } from 'react';

import { StatusDot, type Health } from '@/components/status-dot';

const url = process.env.NEXT_PUBLIC_WS_URL ?? 'ws://localhost:8000/ws';

export function SocketProbe() {
  const [state, setState] = useState<Health>('pending');
  const [detail, setDetail] = useState('connecting');

  useEffect(() => {
    const socket = new WebSocket(`${url}/ping`);
    let sentAt = 0;

    socket.onopen = () => {
      sentAt = performance.now();
      socket.send(JSON.stringify({ hello: 'web' }));
    };

    socket.onmessage = (event) => {
      const message = JSON.parse(event.data);
      if (message.type !== 'echo') return;

      setState('up');
      setDetail(`round trip ${Math.round(performance.now() - sentAt)}ms`);
    };

    socket.onerror = () => {
      setState('down');
      setDetail('no connection');
    };

    return () => socket.close();
  }, []);

  return (
    <div className="flex items-center justify-between border-b border-line px-3 h-row">
      <span className="flex items-center gap-2">
        <StatusDot state={state} />
        websocket
      </span>
      <span className="tabular text-muted">{detail}</span>
    </div>
  );
}
