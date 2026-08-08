import { describe, expect, it } from 'vitest';

import { EMPTY_FILTERS, isFiltering, NO_FILTER, readFilters } from '@/lib/task-filters';

/**
 * The filters live in the URL because the server is the one that applies them.
 * If these two disagree about what the query string means, the list quietly
 * answers a different question than the toolbar is showing.
 */

describe('reading filters out of a URL', () => {
  it('gives the empty set for a bare page', () => {
    expect(readFilters(new URLSearchParams())).toEqual(EMPTY_FILTERS);
  });

  it('reads each one back', () => {
    const params = new URLSearchParams(
      'q=billing&state=s-1&assignee=m-2&priority=0&open=1',
    );

    expect(readFilters(params)).toEqual({
      text: 'billing',
      state: 's-1',
      assignee: 'm-2',
      priority: '0',
      openOnly: true,
    });
  });

  it('treats a missing filter as any, not as an empty match', () => {
    const filters = readFilters(new URLSearchParams('q=billing'));

    expect(filters.state).toBe(NO_FILTER);
    expect(filters.assignee).toBe(NO_FILTER);
    expect(filters.priority).toBe(NO_FILTER);
  });

  it('only counts open as on when it is actually set', () => {
    expect(readFilters(new URLSearchParams('open=0')).openOnly).toBe(false);
    expect(readFilters(new URLSearchParams('open=1')).openOnly).toBe(true);
  });

  it('ignores the task the drawer has open', () => {
    // That one rides in the same query string but is not a filter.
    expect(readFilters(new URLSearchParams('task=ENG-5'))).toEqual(EMPTY_FILTERS);
  });

  it('keeps priority zero, which is a real priority and not an absence', () => {
    expect(readFilters(new URLSearchParams('priority=0')).priority).toBe('0');
  });
});

describe('knowing whether anything is filtered', () => {
  it('says no for the empty set', () => {
    expect(isFiltering(EMPTY_FILTERS)).toBe(false);
  });

  it('says yes for any single one', () => {
    const cases = [
      { text: 'a' },
      { state: 's-1' },
      { assignee: 'm-1' },
      { priority: '2' },
      { openOnly: true },
    ];

    for (const one of cases) {
      expect(isFiltering({ ...EMPTY_FILTERS, ...one })).toBe(true);
    }
  });

  it('is what decides whether the tree may show indentation', () => {
    // A filtered page is a flat list of matches, so indenting it would draw a
    // shape the reader cannot see the rest of.
    expect(isFiltering(readFilters(new URLSearchParams('q=refund')))).toBe(true);
    expect(isFiltering(readFilters(new URLSearchParams('task=ENG-5')))).toBe(false);
  });
});
