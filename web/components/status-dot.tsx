import { cn } from '@/lib/cn';

export type Health = 'up' | 'down' | 'pending';

const tone: Record<Health, string> = {
  up: 'bg-done',
  down: 'bg-danger',
  pending: 'bg-blocked',
};

export function StatusDot({ state, className }: { state: Health; className?: string }) {
  return (
    <span
      className={cn('inline-block size-[6px] shrink-0 rounded-full', tone[state], className)}
    />
  );
}
