'use client';

import Link from 'next/link';
import { useFormStatus } from 'react-dom';

import { Button } from '@/components/ui/button';
import type { FormState } from '@/lib/form';

export function Submit({ label }: { label: string }) {
  const { pending } = useFormStatus();

  return (
    <Button type="submit" size="lg" className="w-full" disabled={pending}>
      {pending ? 'Working' : label}
    </Button>
  );
}

/** Anything the server could not pin to a single input. */
export function FormError({ state }: { state: FormState }) {
  if (!state.error || state.field) return null;

  return (
    <p
      role="alert"
      className="rounded-md bg-destructive/10 px-3 py-2 text-destructive"
    >
      {state.error}
    </p>
  );
}

type ShellProps = {
  title: string;
  intro: string;
  footer: { text: string; linkLabel: string; href: string };
  children: React.ReactNode;
};

export function AuthShell({ title, intro, footer, children }: ShellProps) {
  return (
    <div
      className="w-full max-w-100 rounded-lg border bg-card p-8"
      style={{
        boxShadow: '0 1px 2px rgba(20, 26, 36, 0.04), 0 16px 40px -20px rgba(20, 26, 36, 0.18)',
      }}
    >
      <p className="tabular text-xs tracking-[0.22em] text-muted-foreground uppercase">Task app</p>

      <h1 className="mt-5 text-xl font-medium tracking-tight">{title}</h1>
      <p className="mt-1.5 mb-7 text-muted-foreground">{intro}</p>

      {children}

      <p className="mt-7 border-t pt-5 text-muted-foreground">
        {footer.text}{' '}
        <Link className="text-foreground underline underline-offset-4" href={footer.href}>
          {footer.linkLabel}
        </Link>
      </p>
    </div>
  );
}
