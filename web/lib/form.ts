// Lives outside the action files because a "use server" module is only allowed
// to export async functions.

export type FormState = {
  error: string | null;
  /** Set once a write has come back clean, so a dialog knows it may close. */
  saved?: true;
  /** Set to the address when an action sent an email, so the UI can say so. */
  sent?: string;
  /** Set when the error belongs to one input rather than the form. */
  field?: string;
  /** Form field values to preserve when validation fails */
  values?: Record<string, string>;
};

export const idle: FormState = { error: null };

export function fieldError(state: FormState, name: string): string | undefined {
  return state.field === name ? (state.error ?? undefined) : undefined;
}

export function fieldValue(state: FormState, name: string): string | undefined {
  return state.values?.[name];
}
