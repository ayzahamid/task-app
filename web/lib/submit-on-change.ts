'use client';

import { useEffect, useRef, useState } from 'react';

/**
 * A select that saves the moment you pick something.
 *
 * The obvious version submits inside the change handler, which sends the value
 * that was there before: the field is controlled by a prop that only changes
 * once the server has answered, and React has not re-rendered yet. The write
 * then asks for the value the row already had, which the API accepts happily
 * and nothing appears to happen.
 *
 * So the choice is held locally and the submit waits for the render that
 * carries it. Once the server answers, the prop wins again.
 *
 * Pass `submit` when the field belongs to a form owned by somebody else, such
 * as a drawer where one form holds every property.
 */
export function useSubmitOnChange(serverValue: string, submit?: () => void) {
  const form = useRef<HTMLFormElement>(null);
  const [choice, setChoice] = useState(serverValue);

  // Kept in a ref so a caller passing a fresh arrow each render does not
  // retrigger the effect below.
  const target = useRef(submit);
  target.current = submit;

  useEffect(() => setChoice(serverValue), [serverValue]);

  useEffect(() => {
    if (choice === serverValue) return;

    if (target.current) target.current();
    else form.current?.requestSubmit();
  }, [choice, serverValue]);

  return { form, choice, setChoice };
}

/**
 * A text field the reader edits, seeded from the server.
 *
 * Controlled rather than left uncontrolled with a defaultValue: once the row
 * reloads after a save, that default changes underneath an uncontrolled input,
 * which React ignores and Base UI warns about. Holding the value here makes the
 * field honest about who owns it.
 *
 * The drawer is keyed by task, so moving to another one remounts and reseeds
 * these without any syncing.
 */
export function useDraft(serverValue: string) {
  const [value, setValue] = useState(serverValue);

  return { value, setValue, changed: value !== serverValue };
}
