import { cn } from '@/lib/utils';

export type Health = 'up' | 'down' | 'pending';

const tone: Record<Health, string> = {
  up: 'bg-done',
  down: 'bg-destructive',
  pending: 'bg-blocked',
};

export function StatusDot({ state, className }: { state: Health; className?: string }) {
  return (
    <span
      className={cn('inline-block size-1.5 shrink-0 rounded-full', tone[state], className)}
    />
  );
}
