'use client';

import { useEffect } from 'react';

import { Notice } from '@/components/notice';
import { Button } from '@/components/ui/button';

export default function ErrorPage({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <Notice
      title="That did not work"
      detail="Something failed on the way to this page. Trying again is usually enough."
      action={{ label: 'Go back', href: '/' }}
    >
      <Button variant="outline" size="sm" onClick={reset}>
        Try again
      </Button>
    </Notice>
  );
}
