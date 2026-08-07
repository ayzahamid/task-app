'use client';

import { useCallback, useEffect, useRef, useState } from 'react';

/**
 * A select that saves the moment you pick something.
 *
 * Submitting inside the change handler sends the previous value, because the
 * field is controlled by a prop that only moves once the server answers. The
 * choice is held here instead and the submit waits for the render carrying it.
 *
 * A server value that moves on its own is somebody else's change arriving.
 * Following it is the whole job; answering it would write their change back
 * out again.
 *
 * Pass `submit` when the field belongs to a form owned by somebody else, such
 * as a drawer where one form holds every property.
 */
export function useSubmitOnChange(serverValue: string, submit?: () => void) {
  const form = useRef<HTMLFormElement>(null);
  const [choice, setChoice] = useState(serverValue);
  const ours = useRef(false);

  // Kept in a ref so a caller passing a fresh arrow each render does not
  // retrigger the effect below.
  const target = useRef(submit);
  target.current = submit;

  useEffect(() => {
    ours.current = false;
    setChoice(serverValue);
  }, [serverValue]);

  useEffect(() => {
    if (!ours.current || choice === serverValue) return;

    ours.current = false;
    if (target.current) target.current();
    else form.current?.requestSubmit();
  }, [choice, serverValue]);

  const pick = useCallback((next: string) => {
    ours.current = true;
    setChoice(next);
  }, []);

  return { form, choice, setChoice: pick };
}

/**
 * A text field the reader edits, seeded from the server.
 *
 * Controlled rather than given a defaultValue, which changes underneath an
 * uncontrolled input after a save and is then ignored. The drawer is keyed by
 * task, so moving to another one remounts and reseeds without any syncing.
 */
export function useDraft(serverValue: string) {
  const [value, setValue] = useState(serverValue);

  return { value, setValue, changed: value !== serverValue };
}
