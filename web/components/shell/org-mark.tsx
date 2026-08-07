import { cn } from '@/lib/utils';

// Presentation only, so it is worked out from the slug rather than stored.
// The slug never changes, so neither does the colour.
const TONES = [
  '#2f6df5',
  '#7c5cff',
  '#0f9b9b',
  '#12925a',
  '#b0700c',
  '#cf3b41',
  '#c2410c',
  '#6d28d9',
];

function toneFor(slug: string): string {
  let total = 0;
  for (const character of slug) total = (total + character.charCodeAt(0)) % 997;

  return TONES[total % TONES.length]!;
}

function monogram(name: string): string {
  const words = name.split(/\s+/).filter(Boolean);
  if (words.length === 0) return '?';
  if (words.length === 1) return words[0]!.slice(0, 2).toUpperCase();

  return (words[0]![0]! + words.at(-1)![0]!).toUpperCase();
}

export function OrgMark({
  name,
  slug,
  className,
}: {
  name: string;
  slug: string;
  className?: string;
}) {
  return (
    <span
      aria-hidden
      className={cn(
        'grid size-6 shrink-0 place-items-center rounded-md text-[10px] font-semibold text-white',
        className,
      )}
      style={{ background: toneFor(slug) }}
    >
      {monogram(name)}
    </span>
  );
}
