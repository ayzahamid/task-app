import { Skeleton } from '@/components/ui/skeleton';

/**
 * The shape of a list while its data is on the way.
 *
 * Matched to the real row height so the page does not jump when the content
 * lands, which is the whole reason for showing anything at all.
 */
export function LoadingRows({ rows = 8, bars = 4 }: { rows?: number; bars?: number }) {
  const widths = ['w-16', 'w-full', 'w-20', 'w-24', 'w-14', 'w-12'];

  return (
    <div className="min-h-0 flex-1 overflow-hidden">
      <div className="flex h-8 items-center gap-3 border-b bg-background px-4" />

      {Array.from({ length: rows }).map((_, row) => (
        <div key={row} className="flex h-row items-center gap-3 border-b px-4">
          {Array.from({ length: bars }).map((_, cell) => (
            <Skeleton
              key={cell}
              className={`h-3 ${cell === 1 ? 'flex-1' : widths[cell % widths.length]}`}
              style={{ opacity: 1 - row * 0.09 }}
            />
          ))}
        </div>
      ))}
    </div>
  );
}

export function LoadingHeader() {
  return (
    <header className="flex h-12 shrink-0 items-center gap-3 border-b bg-card px-4">
      <Skeleton className="h-3.5 w-32" />
      <Skeleton className="h-3 w-24" />
    </header>
  );
}
