import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';

type Props = React.ComponentProps<typeof Input> & {
  label: string;
  name: string;
  error?: string;
  hint?: string;
};

/**
 * Label, input and message as one unit.
 *
 * Every form in the app needs the same four pieces wired together the same
 * way, so they are assembled once here rather than at each call site.
 */
export function TextField({ label, name, error, hint, ...props }: Props) {
  const invalid = Boolean(error);

  return (
    <Field data-invalid={invalid}>
      <FieldLabel htmlFor={name}>{label}</FieldLabel>
      <Input id={name} name={name} aria-invalid={invalid} {...props} />
      {hint && !invalid ? <FieldDescription>{hint}</FieldDescription> : null}
      <FieldError>{error}</FieldError>
    </Field>
  );
}
