'use client';

import { useWorkspaceLive } from '@/lib/live';
import { cn } from '@/lib/utils';

type Props = {
  slug: string;
  workspace: string;
  /** So changes this person made do not bounce back at them. */
  viewerId: string;
};

/**
 * Opens the workspace socket and says whether it is up.
 *
 * Small on purpose. It is only worth a word when something is wrong, and when
 * everything is fine the dot is the whole message.
 */
export function LiveStatus({ slug, workspace, viewerId }: Props) {
  const connected = useWorkspaceLive(slug, workspace, viewerId);

  return (
    <span
      className="flex items-center gap-1.5 text-muted-foreground"
      title={
        connected
          ? 'Changes from other people appear here as they happen'
          : 'Not connected. Trying again.'
      }
    >
      <span
        className={cn(
          'size-1.5 rounded-full',
          connected ? 'bg-done' : 'animate-pulse bg-muted-foreground',
        )}
      />
      {connected ? 'Live' : 'Reconnecting'}
    </span>
  );
}
