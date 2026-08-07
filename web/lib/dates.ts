const MONTHS = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
];

/**
 * Dates are handled as plain YYYY-MM-DD strings, never as Date objects.
 *
 * A due date is a day, not a moment. Parsing one into a Date drags in the
 * reader's timezone, and formatting it drags in their locale, so the server and
 * the browser render different text and hydration complains. Working on the
 * parts keeps both sides identical.
 */
function parts(iso: string): [number, number, number] {
  const [year, month, day] = iso.split('-').map(Number);
  return [year ?? 0, month ?? 1, day ?? 1];
}

export function daysBetween(from: string, to: string): number {
  const [fy, fm, fd] = parts(from);
  const [ty, tm, td] = parts(to);

  return Math.round((Date.UTC(ty, tm - 1, td) - Date.UTC(fy, fm - 1, fd)) / 86_400_000);
}

export function shortDate(iso: string): string {
  const [, month, day] = parts(iso);
  return `${day} ${MONTHS[month - 1]}`;
}

export function longDate(iso: string): string {
  const [year, month, day] = parts(iso);
  return `${day} ${MONTHS[month - 1]} ${year}`;
}

/** How a due date reads in a dense row, relative to the day the page was built. */
export function dueLabel(
  due: string | null,
  today: string,
): { text: string; late: boolean } | null {
  if (!due) return null;

  const days = daysBetween(today, due);

  if (days < 0) return { text: `${-days}d late`, late: true };
  if (days === 0) return { text: 'today', late: true };
  if (days <= 14) return { text: `${days}d`, late: false };

  return { text: shortDate(due), late: false };
}

const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

/**
 * How long ago something happened, measured against a moment the server chose.
 *
 * The reference is passed in for the same reason dates are handled as strings.
 * Reading the browser clock here would give a different answer than the server
 * gave a moment earlier, and React would call that a hydration error.
 */
export function timeAgo(iso: string, now: string): string {
  const gap = Date.parse(now) - Date.parse(iso);

  if (gap < MINUTE) return 'just now';
  if (gap < HOUR) return `${Math.floor(gap / MINUTE)}m ago`;
  if (gap < DAY) return `${Math.floor(gap / HOUR)}h ago`;
  if (gap < 7 * DAY) return `${Math.floor(gap / DAY)}d ago`;
  return shortDate(iso.slice(0, 10));
}
