'use client';

import { LoaderCircle } from 'lucide-react';
import { useActionState, useEffect, useRef, useState } from 'react';
import { useFormStatus } from 'react-dom';

import { deleteComment, editComment, postComment } from '@/app/[slug]/actions';
import { MemberAvatar } from '@/components/org/member-avatar';
import { MentionBox } from '@/components/tasks/mention-box';
import { Button } from '@/components/ui/button';
import { timeAgo } from '@/lib/dates';
import { idle } from '@/lib/form';
import type { Comment, User, WorkspacePerson } from '@/lib/types';
import { cn } from '@/lib/utils';

const MENTION = /(@[A-Za-z0-9][A-Za-z0-9._-]*)/g;

/** Marks the names that resolved to somebody, and leaves the rest as text. */
function Body({ text, handles }: { text: string; handles: Set<string> }) {
  return (
    <p className="whitespace-pre-wrap">
      {text.split(MENTION).map((piece, at) =>
        piece.startsWith('@') && handles.has(piece.slice(1).toLowerCase()) ? (
          <span key={at} className="rounded bg-primary/10 px-0.5 font-medium text-primary">
            {piece}
          </span>
        ) : (
          piece
        ),
      )}
    </p>
  );
}

function PostButton({ disabled }: { disabled: boolean }) {
  const { pending } = useFormStatus();

  return (
    <Button type="submit" size="sm" disabled={disabled || pending}>
      {pending ? <LoaderCircle className="animate-spin" /> : null}
      {pending ? 'Posting' : 'Comment'}
    </Button>
  );
}

function SavingRow({ label }: { label: string }) {
  const { pending } = useFormStatus();

  return (
    <Button type="submit" size="sm" variant="outline" disabled={pending}>
      {pending ? <LoaderCircle className="animate-spin" /> : null}
      {pending ? 'Saving' : label}
    </Button>
  );
}

function DeleteButton() {
  const { pending } = useFormStatus();

  return (
    <button
      type="submit"
      className="text-muted-foreground hover:text-destructive disabled:opacity-50"
      disabled={pending}
    >
      {pending ? 'Deleting' : 'Delete'}
    </button>
  );
}

type Scope = { slug: string; workspace: string; task: string };

function Scoped({ scope, comment }: { scope: Scope; comment?: string }) {
  return (
    <>
      <input type="hidden" name="slug" value={scope.slug} />
      <input type="hidden" name="workspace" value={scope.workspace} />
      <input type="hidden" name="task" value={scope.task} />
      {comment ? <input type="hidden" name="comment" value={comment} /> : null}
    </>
  );
}

function Entry({
  scope,
  comment,
  people,
  handles,
  now,
  mine,
  canRemove,
}: {
  scope: Scope;
  comment: Comment;
  people: WorkspacePerson[];
  handles: Set<string>;
  now: string;
  mine: boolean;
  canRemove: boolean;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(comment.body);
  const [saved, save] = useActionState(editComment, idle);
  const [removed, remove] = useActionState(deleteComment, idle);
  const form = useRef<HTMLFormElement>(null);

  // The server is the one that decides an edit landed, so the box closes on
  // its word rather than the moment the button was pressed.
  useEffect(() => {
    if (saved.saved) setEditing(false);
  }, [saved.saved]);

  const author = comment.author?.user;

  return (
    <li className="group/comment flex gap-2.5 py-2.5">
      {author ? (
        <MemberAvatar user={author} className="mt-0.5 size-6" />
      ) : (
        <span className="mt-0.5 size-6 rounded-sm bg-muted" />
      )}

      <div className="min-w-0 flex-1">
        <div className="flex items-baseline gap-2">
          <span className="font-medium">{author?.display_name ?? 'Somebody who left'}</span>
          <span className="text-muted-foreground">{timeAgo(comment.created_at, now)}</span>
          {comment.edited_at ? <span className="text-muted-foreground">edited</span> : null}

          <span className="ml-auto flex gap-2 opacity-0 group-hover/comment:opacity-100 focus-within:opacity-100">
            {mine && !editing ? (
              <button
                type="button"
                onClick={() => {
                  setDraft(comment.body);
                  setEditing(true);
                }}
                className="text-muted-foreground hover:text-foreground"
              >
                Edit
              </button>
            ) : null}

            {canRemove ? (
              <form action={remove}>
                <Scoped scope={scope} comment={comment.id} />
                <DeleteButton />
              </form>
            ) : null}
          </span>
        </div>

        {editing ? (
          <form ref={form} action={save} className="mt-1.5 space-y-2">
            <Scoped scope={scope} comment={comment.id} />
            <MentionBox
              name="body"
              value={draft}
              onChange={setDraft}
              people={people}
              rows={3}
              onSubmit={() => form.current?.requestSubmit()}
            />
            <div className="flex items-center gap-2">
              <SavingRow label="Save" />
              <Button type="button" size="sm" variant="ghost" onClick={() => setEditing(false)}>
                Cancel
              </Button>
              {saved.error ? <span className="text-destructive">{saved.error}</span> : null}
            </div>
          </form>
        ) : (
          <div className="mt-0.5">
            <Body text={comment.body} handles={handles} />
          </div>
        )}

        {removed.error ? (
          <p role="alert" className="mt-1 text-destructive">
            {removed.error}
          </p>
        ) : null}
      </div>
    </li>
  );
}

type Props = {
  slug: string;
  workspace: string;
  taskKey: string;
  comments: Comment[];
  /** Older ones the server has but did not send. */
  older: number;
  people: WorkspacePerson[];
  viewer: User;
  viewerId: string;
  canModerate: boolean;
  now: string;
};

export function TaskComments({
  slug,
  workspace,
  taskKey,
  comments,
  older,
  people,
  viewer,
  viewerId,
  canModerate,
  now,
}: Props) {
  const [posted, post] = useActionState(postComment, idle);
  const [draft, setDraft] = useState('');
  const form = useRef<HTMLFormElement>(null);
  const scope = { slug, workspace, task: taskKey };

  // Clearing on the server's word, not on submit, so a comment the server
  // refused is still there to fix rather than gone.
  useEffect(() => {
    if (posted.saved) setDraft('');
  }, [posted.saved]);

  const handles = new Set(
    people.map((person) => person.handle).filter((handle): handle is string => !!handle),
  );

  return (
    <div>
      {older > 0 ? (
        <p className="border-b pb-2 text-muted-foreground">
          {older === 1 ? '1 earlier comment' : `${older} earlier comments`}. The newest are
          shown.
        </p>
      ) : null}

      {comments.length === 0 ? (
        <p className="py-2 text-muted-foreground">
          No comments yet. Type @ to bring somebody in.
        </p>
      ) : (
        <ul className="divide-y">
          {comments.map((comment) => (
            <Entry
              key={comment.id}
              scope={scope}
              comment={comment}
              people={people}
              handles={handles}
              now={now}
              mine={comment.author?.id === viewerId}
              canRemove={comment.author?.id === viewerId || canModerate}
            />
          ))}
        </ul>
      )}

      <form ref={form} action={post} className="mt-3 flex gap-2.5">
        <MemberAvatar user={viewer} className="mt-1.5 size-6" />

        <div className="min-w-0 flex-1 space-y-2">
          <Scoped scope={scope} />
          <MentionBox
            name="body"
            value={draft}
            onChange={setDraft}
            people={people}
            placeholder="Leave a comment. Type @ to name somebody."
            onSubmit={() => form.current?.requestSubmit()}
          />

          <div className="flex items-center gap-2">
            <PostButton disabled={!draft.trim()} />
            <span className={cn('text-muted-foreground', posted.error && 'text-destructive')}>
              {posted.error ?? 'Cmd or Ctrl and Enter posts'}
            </span>
          </div>
        </div>
      </form>
    </div>
  );
}
