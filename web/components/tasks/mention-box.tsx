'use client';

import { useRef, useState } from 'react';

import { MemberAvatar } from '@/components/org/member-avatar';
import { Textarea } from '@/components/ui/textarea';
import type { WorkspacePerson } from '@/lib/types';
import { cn } from '@/lib/utils';

// The name being typed, from an @ back to the caret. Only counts at the start
// of a word, so an email address in the middle of a sentence is left alone.
const TYPING = /(^|\s)@([A-Za-z0-9._-]*)$/;

const SHOWN = 5;

type Props = {
  name: string;
  value: string;
  onChange: (value: string) => void;
  people: WorkspacePerson[];
  placeholder?: string;
  rows?: number;
  className?: string;
  onSubmit?: () => void;
};

/**
 * A textarea that offers names once somebody types an @.
 *
 * The list only holds people who can open this workspace and whose handle is
 * theirs alone, which is the same list the server resolves against. Offering a
 * name that would not resolve is worse than offering nothing.
 */
export function MentionBox({
  name,
  value,
  onChange,
  people,
  placeholder,
  rows = 3,
  className,
  onSubmit,
}: Props) {
  const box = useRef<HTMLTextAreaElement>(null);
  const [query, setQuery] = useState<string | null>(null);
  const [active, setActive] = useState(0);

  const matches =
    query === null
      ? []
      : people
          .filter((person) => person.handle?.startsWith(query.toLowerCase()))
          .slice(0, SHOWN);

  const open = matches.length > 0;

  const look = (text: string, caret: number) => {
    const found = TYPING.exec(text.slice(0, caret));
    setQuery(found ? (found[2] ?? '') : null);
    setActive(0);
  };

  const pick = (person: WorkspacePerson) => {
    const field = box.current;
    if (!field || !person.handle) return;

    const caret = field.selectionStart;
    const before = value.slice(0, caret).replace(TYPING, `$1@${person.handle} `);
    const next = before + value.slice(caret);

    onChange(next);
    setQuery(null);
    // Put the caret after the name that was just inserted rather than letting
    // it snap to the end of whatever came after.
    requestAnimationFrame(() => {
      field.focus();
      field.setSelectionRange(before.length, before.length);
    });
  };

  const onKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (open) {
      if (event.key === 'ArrowDown') {
        event.preventDefault();
        setActive((at) => (at + 1) % matches.length);
        return;
      }
      if (event.key === 'ArrowUp') {
        event.preventDefault();
        setActive((at) => (at - 1 + matches.length) % matches.length);
        return;
      }
      if (event.key === 'Enter' || event.key === 'Tab') {
        event.preventDefault();
        const chosen = matches[active];
        if (chosen) pick(chosen);
        return;
      }
      if (event.key === 'Escape') {
        event.preventDefault();
        setQuery(null);
        return;
      }
    }

    // Enter alone starts a new line, because a comment is often more than one.
    if (event.key === 'Enter' && (event.metaKey || event.ctrlKey)) {
      event.preventDefault();
      onSubmit?.();
    }
  };

  return (
    <div className="relative">
      <Textarea
        ref={box}
        name={name}
        value={value}
        rows={rows}
        placeholder={placeholder}
        className={cn('resize-none', className)}
        onChange={(event) => {
          onChange(event.target.value);
          look(event.target.value, event.target.selectionStart);
        }}
        onKeyDown={onKeyDown}
        onBlur={() => setQuery(null)}
        onClick={(event) => look(value, event.currentTarget.selectionStart)}
      />

      {open ? (
        <ul className="absolute bottom-full left-0 z-50 mb-1 w-56 overflow-hidden rounded-md border bg-popover py-1 shadow-md">
          {matches.map((person, at) => (
            <li key={person.member.id}>
              <button
                type="button"
                // Firing before blur, which would close the list first.
                onMouseDown={(event) => {
                  event.preventDefault();
                  pick(person);
                }}
                onMouseEnter={() => setActive(at)}
                className={cn(
                  'flex w-full items-center gap-2 px-2 py-1.5 text-left',
                  at === active && 'bg-accent',
                )}
              >
                <MemberAvatar user={person.member.user} className="size-5" />
                <span className="min-w-0 flex-1 truncate">
                  {person.member.user.display_name}
                </span>
                <span className="shrink-0 text-muted-foreground">@{person.handle}</span>
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
