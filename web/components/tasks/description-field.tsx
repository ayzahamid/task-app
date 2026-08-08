'use client';

import { useEffect, useRef, useState } from 'react';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

import { Textarea } from '@/components/ui/textarea';
import { cn } from '@/lib/utils';

/**
 * Renders the description, and turns into the editor when you click it.
 *
 * react-markdown builds React elements rather than a string of HTML, so
 * anything somebody types is text and never markup. That is the reason for the
 * dependency: hand rolling this would mean either escaping everything by hand
 * or trusting the input.
 */
export function DescriptionField({
  value,
  onChange,
  onCommit,
  className,
}: {
  value: string;
  onChange: (next: string) => void;
  onCommit: () => void;
  className?: string;
}) {
  const [editing, setEditing] = useState(false);
  const box = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (!editing) return;
    const field = box.current;
    if (!field) return;

    field.focus();
    // Caret at the end rather than wherever the click landed, because the
    // rendered text and the source are different shapes.
    field.setSelectionRange(field.value.length, field.value.length);
  }, [editing]);

  if (editing) {
    return (
      <Textarea
        ref={box}
        name="description"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        onBlur={() => {
          setEditing(false);
          onCommit();
        }}
        rows={6}
        placeholder="Add a description. Markdown works here."
        aria-label="Description"
        className={cn('resize-none px-2', className)}
      />
    );
  }

  return (
    <>
      {/* The value still has to reach the form, which posts every field at once. */}
      <input type="hidden" name="description" value={value} />

      <button
        type="button"
        onClick={() => setEditing(true)}
        aria-label="Edit the description"
        className="w-full rounded-md px-2 py-1.5 text-left hover:bg-accent"
      >
        {value.trim() ? (
          <div className="prose-task">
            <Markdown remarkPlugins={[remarkGfm]}>{value}</Markdown>
          </div>
        ) : (
          <span className="text-muted-foreground">Add a description</span>
        )}
      </button>
    </>
  );
}
