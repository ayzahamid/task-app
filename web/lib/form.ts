// Lives outside the action files because a "use server" module is only allowed
// to export async functions.

export type FormState = {
  error: string | null;
  /** Set to the address when an action sent an email, so the UI can say so. */
  sent?: string;
  /** Set when the error belongs to one input rather than the form. */
  field?: string;
};

export const idle: FormState = { error: null };

export function fieldError(state: FormState, name: string): string | undefined {
  return state.field === name ? (state.error ?? undefined) : undefined;
}
