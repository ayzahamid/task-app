import Link from 'next/link';

import { buttonVariants } from '@/components/ui/button';

type Props = {
  title: string;
  detail: string;
  action?: { label: string; href: string };
  children?: React.ReactNode;
};

/** A whole page that exists only to explain why there is nothing else on it. */
export function Notice({ title, detail, action, children }: Props) {
  return (
    <main className="flex min-h-dvh items-center justify-center px-4 py-12">
      <div className="w-full max-w-100 rounded-lg border bg-card p-8">
        <h1 className="font-medium">{title}</h1>
        <p className="mt-1.5 mb-6 text-muted-foreground">{detail}</p>

        <div className="flex items-center gap-2">
          {action ? (
            <Link href={action.href} className={buttonVariants({ size: 'sm' })}>
              {action.label}
            </Link>
          ) : null}
          {children}
        </div>
      </div>
    </main>
  );
}
