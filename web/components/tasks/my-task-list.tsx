import Link from 'next/link';

import { PriorityMark } from '@/components/tasks/pickers';
import { Badge } from '@/components/ui/badge';
import { dueLabel } from '@/lib/dates';
import type { MyTask } from '@/lib/types';
import { cn } from '@/lib/utils';

/**
 * Work from every workspace at once, sorted by deadline.
 *
 * Deliberately read only. Editing happens where the task lives, because
 * a state select here would need that workspace's workflow, and each of them
 * has its own.
 */
export function MyTaskList({
  slug,
  tasks,
  name,
  today,
}: {
  slug: string;
  tasks: MyTask[];
  name: string;
  today: string;
}) {
  if (tasks.length === 0) {
    return (
      <div className="flex flex-1 items-center justify-center p-10">
        <div className="max-w-sm text-center">
          <p className="font-medium">Nothing on your plate</p>
          <p className="mt-1 text-muted-foreground">
            No open task in any workspace is assigned to {name}.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-0 flex-1 overflow-y-auto">
      {tasks.map((task) => {
        const due = dueLabel(task.due_date, today);

        return (
          <Link
            key={task.id}
            href={`/${slug}/${task.workspace_key}`}
            className="flex h-row items-center gap-3 border-b px-4 hover:bg-card"
          >
            <Badge variant="secondary" className="tabular w-14 shrink-0 justify-center">
              {task.workspace_key}
            </Badge>
            <span className="tabular w-16 shrink-0 text-muted-foreground">{task.key}</span>

            <span
              className="size-1.5 shrink-0 rounded-full"
              style={{ background: task.state.color }}
            />
            <span className="min-w-0 flex-1 truncate">{task.title}</span>

            <PriorityMark priority={task.priority} />

            <span className="w-28 shrink-0 truncate text-right text-muted-foreground">
              {task.state.name}
            </span>

            <span
              className={cn(
                'tabular w-16 shrink-0 text-right text-[11px]',
                due?.late ? 'text-destructive' : 'text-muted-foreground',
              )}
            >
              {due?.text ?? ''}
            </span>
          </Link>
        );
      })}
    </div>
  );
}
