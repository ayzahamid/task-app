export function PageHeader({
  title,
  meta,
  actions,
}: {
  title: React.ReactNode;
  meta?: React.ReactNode;
  actions?: React.ReactNode;
}) {
  return (
    <header className="flex h-12 shrink-0 items-center gap-3 border-b bg-card px-4">
      <h1 className="shrink-0 font-medium">{title}</h1>
      {meta ? <span className="min-w-0 truncate text-muted-foreground">{meta}</span> : null}
      {actions ? <span className="ml-auto flex items-center gap-2">{actions}</span> : null}
    </header>
  );
}

/**
 * A band across the content: column headings, group headings, toolbars.
 *
 * The page itself is white so dense rows read as one surface. These strips are
 * the only tinted thing, which is what gives the list its structure.
 */
export function Band({
  children,
  className,
  sticky,
}: {
  children: React.ReactNode;
  className?: string;
  sticky?: boolean;
}) {
  return (
    <div
      className={[
        'flex h-8 items-center gap-3 border-b bg-background px-4',
        'text-[11px] font-medium tracking-wider text-muted-foreground uppercase',
        sticky ? 'sticky top-0 z-20' : '',
        className ?? '',
      ].join(' ')}
    >
      {children}
    </div>
  );
}
