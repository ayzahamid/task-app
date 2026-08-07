import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';

type Props = React.ComponentProps<typeof Input> & {
  label: string;
  name: string;
  error?: string;
  hint?: string;
  /** Sits opposite the label, for things like a forgotten password link. */
  action?: React.ReactNode;
};

/**
 * Label, input and message as one unit.
 *
 * Every form in the app needs the same four pieces wired together the same
 * way, so they are assembled once here rather than at each call site.
 */
export function TextField({ label, name, error, hint, action, ...props }: Props) {
  const invalid = Boolean(error);

  return (
    <Field data-invalid={invalid}>
      <span className="flex items-baseline justify-between gap-2">
        <FieldLabel htmlFor={name}>{label}</FieldLabel>
        {action}
      </span>
      <Input id={name} name={name} aria-invalid={invalid} {...props} />
      {hint && !invalid ? <FieldDescription>{hint}</FieldDescription> : null}
      <FieldError>{error}</FieldError>
    </Field>
  );
}
