import { describe, expect, it } from 'vitest';

import { daysBetween, dueLabel, longDate, shortDate, timeAgo } from '@/lib/dates';

describe('reading a date', () => {
  it('counts whole days between two of them', () => {
    expect(daysBetween('2026-03-01', '2026-03-08')).toBe(7);
    expect(daysBetween('2026-03-08', '2026-03-01')).toBe(-7);
    expect(daysBetween('2026-03-01', '2026-03-01')).toBe(0);
  });

  it('counts across a month and a year', () => {
    expect(daysBetween('2026-02-27', '2026-03-01')).toBe(2);
    expect(daysBetween('2025-12-31', '2026-01-01')).toBe(1);
  });

  it('counts across a leap day', () => {
    expect(daysBetween('2028-02-28', '2028-03-01')).toBe(2);
  });

  it('writes the day and the month', () => {
    expect(shortDate('2026-03-08')).toBe('8 Mar');
    expect(longDate('2026-03-08')).toBe('8 Mar 2026');
  });
});

describe('how a due date reads in a row', () => {
  const today = '2026-03-08';

  it('says nothing when there is no date', () => {
    expect(dueLabel(null, today)).toBeNull();
  });

  it('says today rather than dating it', () => {
    expect(dueLabel('2026-03-08', today)?.text).toBe('today');
  });

  it('counts the days for anything inside a fortnight', () => {
    expect(dueLabel('2026-03-09', today)?.text).toBe('1d');
    expect(dueLabel('2026-03-22', today)?.text).toBe('14d');
  });

  it('falls back to the date once it is further off than that', () => {
    expect(dueLabel('2026-03-23', today)?.text).toBe('23 Mar');
  });

  it('says how late something already is', () => {
    expect(dueLabel('2026-03-01', today)).toEqual({ text: '7d late', late: true });
  });

  it('flags today as urgent too, which is what turns the row red', () => {
    expect(dueLabel(today, today)?.late).toBe(true);
    expect(dueLabel('2026-03-09', today)?.late).toBe(false);
  });
});

describe('how long ago something happened', () => {
  // Passed in rather than read from the clock, so the server and the browser
  // cannot render two different answers for the same comment.
  const now = '2026-03-08T12:00:00Z';

  it('rounds the recent past to words', () => {
    expect(timeAgo('2026-03-08T11:59:30Z', now)).toBe('just now');
    expect(timeAgo('2026-03-08T11:45:00Z', now)).toBe('15m ago');
    expect(timeAgo('2026-03-08T09:00:00Z', now)).toBe('3h ago');
    expect(timeAgo('2026-03-06T12:00:00Z', now)).toBe('2d ago');
  });

  it('gives up and shows the date after a week', () => {
    expect(timeAgo('2026-02-20T12:00:00Z', now)).toBe('20 Feb');
  });

  it('does not depend on the machine clock', () => {
    const answer = timeAgo('2026-03-08T11:00:00Z', now);

    expect(answer).toBe('1h ago');
    expect(timeAgo('2026-03-08T11:00:00Z', now)).toBe(answer);
  });
});
