import { cn } from '@/lib/utils';

export type Health = 'up' | 'down' | 'pending' | 'absent';

const tone: Record<Health, string> = {
  up: 'bg-done',
  down: 'bg-destructive',
  pending: 'bg-blocked',
  // Nothing is wrong, there is just nothing there. Grey rather than red, or
  // the page cries about a service the deployment chose not to run.
  absent: 'bg-muted-foreground',
};

export function StatusDot({ state, className }: { state: Health; className?: string }) {
  return (
    <span
      className={cn('inline-block size-1.5 shrink-0 rounded-full', tone[state], className)}
    />
  );
}
