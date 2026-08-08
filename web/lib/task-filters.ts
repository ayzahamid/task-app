'use client';

import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useCallback, useEffect, useState, useTransition } from 'react';

/**
 * The filters that decide which tasks the server sends back.
 *
 * They live in the URL rather than in component state, for three reasons: the
 * page is rendered on the server and cannot read component state, a filtered
 * view is then a link somebody can send, and a live refresh keeps whatever was
 * being looked at.
 *
 * Grouping is deliberately not here. It only changes how the same tasks are
 * drawn, so making it a round trip would be a slower answer to the same
 * question.
 */
export type Filters = {
  text: string;
  state: string;
  assignee: string;
  priority: string;
  openOnly: boolean;
};

export const NO_FILTER = 'any';

export const EMPTY_FILTERS: Filters = {
  text: '',
  state: NO_FILTER,
  assignee: NO_FILTER,
  priority: NO_FILTER,
  openOnly: false,
};

// Long enough that a word typed at speed is one request, short enough that the
// list does not feel like it is lagging behind the keyboard.
const SETTLE = 300;

export function isFiltering(filters: Filters): boolean {
  return (
    filters.text !== '' ||
    filters.state !== NO_FILTER ||
    filters.assignee !== NO_FILTER ||
    filters.priority !== NO_FILTER ||
    filters.openOnly
  );
}

export function readFilters(params: URLSearchParams): Filters {
  return {
    text: params.get('q') ?? '',
    state: params.get('state') ?? NO_FILTER,
    assignee: params.get('assignee') ?? NO_FILTER,
    priority: params.get('priority') ?? NO_FILTER,
    openOnly: params.get('open') === '1',
  };
}

function writeFilters(filters: Filters, keep: URLSearchParams): URLSearchParams {
  const next = new URLSearchParams();

  // Whichever task is open survives a filter change. Everything else about the
  // previous query is replaced rather than merged, so clearing really clears,
  // and asking for a different slice starts that slice from the top again.
  const open = keep.get('task');
  if (open) next.set('task', open);

  if (filters.text) next.set('q', filters.text);
  if (filters.state !== NO_FILTER) next.set('state', filters.state);
  if (filters.assignee !== NO_FILTER) next.set('assignee', filters.assignee);
  if (filters.priority !== NO_FILTER) next.set('priority', filters.priority);
  if (filters.openOnly) next.set('open', '1');

  return next;
}

export function useTaskFilters() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const [loading, navigate] = useTransition();

  const applied = readFilters(params);
  // Typing has to feel immediate, so the box is driven from here and the URL
  // catches up once the typing stops.
  const [draft, setDraft] = useState(applied.text);

  useEffect(() => setDraft(applied.text), [applied.text]);

  const go = useCallback(
    (filters: Filters, current: URLSearchParams) => {
      const query = writeFilters(filters, current).toString();
      navigate(() =>
        router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false }),
      );
    },
    [pathname, router],
  );

  const set = (patch: Partial<Filters>) => {
    if (patch.text !== undefined) setDraft(patch.text);
    go({ ...applied, ...patch }, params);
  };

  // The search box is the only one that waits, because it changes per keystroke.
  useEffect(() => {
    if (draft === applied.text) return;

    const timer = setTimeout(() => go({ ...applied, text: draft }, params), SETTLE);
    return () => clearTimeout(timer);
  }, [draft, applied, params, go]);

  const showMore = (upTo: number) => {
    const next = new URLSearchParams(params);
    next.set('show', String(upTo));
    navigate(() => router.replace(`${pathname}?${next}`, { scroll: false }));
  };

  return { filters: { ...applied, text: draft }, applied, set, showMore, loading };
}
