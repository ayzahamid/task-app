import { act, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { useDraft, useSubmitOnChange } from '@/lib/submit-on-change';

/**
 * A select controlled straight from the server value submitted before React
 * had re-rendered, so the request carried the value the row already had. The
 * API accepted it, answered 200, and nothing moved.
 */

let picked: (value: string) => void = () => {};
let currentChoice = '';

function Picker({ serverValue, submit }: { serverValue: string; submit?: () => void }) {
  const { choice, setChoice } = useSubmitOnChange(serverValue, submit);
  picked = setChoice;
  currentChoice = choice;

  return <span data-testid="choice">{choice}</span>;
}

afterEach(() => {
  picked = () => {};
  currentChoice = '';
});

describe('a field that saves as soon as it changes', () => {
  it('starts on whatever the server said', () => {
    render(<Picker serverValue="backlog" />);

    expect(screen.getByTestId('choice').textContent).toBe('backlog');
  });

  it('does not submit while the choice still matches the server', () => {
    const submit = vi.fn();
    render(<Picker serverValue="backlog" submit={submit} />);

    expect(submit).not.toHaveBeenCalled();
  });

  it('submits once a different value is picked', () => {
    const submit = vi.fn();
    render(<Picker serverValue="backlog" submit={submit} />);

    act(() => picked('done'));

    expect(submit).toHaveBeenCalledTimes(1);
  });

  it('has already rendered the new value by the time it submits', () => {
    // The whole point. If this read 'backlog' the form would post the old one.
    const seen: string[] = [];
    render(<Picker serverValue="backlog" submit={() => seen.push(currentChoice)} />);

    act(() => picked('done'));

    expect(seen).toEqual(['done']);
  });

  it('stops submitting once the server catches up', () => {
    const submit = vi.fn();
    const { rerender } = render(<Picker serverValue="backlog" submit={submit} />);

    act(() => picked('done'));
    rerender(<Picker serverValue="done" submit={submit} />);

    expect(submit).toHaveBeenCalledTimes(1);
  });

  it('follows the server when somebody else changes the row', () => {
    const submit = vi.fn();
    const { rerender } = render(<Picker serverValue="backlog" submit={submit} />);

    // What a live refresh does: the value moves underneath without a pick.
    rerender(<Picker serverValue="in-progress" submit={submit} />);

    expect(screen.getByTestId('choice').textContent).toBe('in-progress');
    expect(submit).not.toHaveBeenCalled();
  });

  it('does not fire again for a fresh submit function each render', () => {
    const submit = vi.fn();
    const { rerender } = render(<Picker serverValue="backlog" submit={() => submit()} />);

    act(() => picked('done'));
    rerender(<Picker serverValue="backlog" submit={() => submit()} />);
    rerender(<Picker serverValue="backlog" submit={() => submit()} />);

    expect(submit).toHaveBeenCalledTimes(1);
  });
});

function Draft({ serverValue }: { serverValue: string }) {
  const draft = useDraft(serverValue);
  const [, force] = useState(0);
  picked = (next) => {
    draft.setValue(next);
    force((n) => n + 1);
  };

  return (
    <span data-testid="draft" data-changed={String(draft.changed)}>
      {draft.value}
    </span>
  );
}

describe('a text field seeded from the server', () => {
  it('is controlled from the first render, not left to a default', () => {
    render(<Draft serverValue="Ship it" />);

    expect(screen.getByTestId('draft').textContent).toBe('Ship it');
  });

  it('knows when it is dirty, so a blur can decide whether to save', () => {
    render(<Draft serverValue="Ship it" />);

    expect(screen.getByTestId('draft').dataset.changed).toBe('false');

    act(() => picked('Ship it tomorrow'));

    expect(screen.getByTestId('draft').dataset.changed).toBe('true');
  });

  it('is clean again once the text matches the server', () => {
    render(<Draft serverValue="Ship it" />);

    act(() => picked('Ship it tomorrow'));
    act(() => picked('Ship it'));

    expect(screen.getByTestId('draft').dataset.changed).toBe('false');
  });
});
