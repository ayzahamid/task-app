import Link from 'next/link';

import { PageHeader } from '@/components/shell/page-header';
import { MyTaskList } from '@/components/tasks/my-task-list';
import { buttonVariants } from '@/components/ui/button';
import { read } from '@/lib/server-api';
import { requireMembership } from '@/lib/session';
import type { MyTask } from '@/lib/types';

export const metadata = { title: 'My tasks' };

type Props = {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ all?: string }>;
};

export default async function MyTasksPage({ params, searchParams }: Props) {
  const { slug } = await params;
  const { all } = await searchParams;
  const { session } = await requireMembership(slug);

  const showFinished = all === '1';
  const tasks = await read<MyTask[]>(
    `/orgs/${slug}/tasks?mine=true&open_only=${showFinished ? 'false' : 'true'}`,
  );
  if (!tasks) throw new Error('Could not load your tasks');

  return (
    <>
      <PageHeader
        title="My tasks"
        meta={`${tasks.length} across every workspace you can see`}
        actions={
          <Link
            href={showFinished ? `/${slug}/my-tasks` : `/${slug}/my-tasks?all=1`}
            className={buttonVariants({ variant: 'outline', size: 'sm' })}
          >
            {showFinished ? 'Hide finished' : 'Show finished'}
          </Link>
        }
      />

      <MyTaskList
        slug={slug}
        tasks={tasks}
        name={session.user.display_name}
        today={new Date().toISOString().slice(0, 10)}
      />
    </>
  );
}
