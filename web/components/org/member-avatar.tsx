import { Avatar, AvatarFallback } from '@/components/ui/avatar';
import { cn } from '@/lib/utils';
import type { User } from '@/lib/types';

/**
 * The colour comes from the server so it stays the same everywhere the person
 * appears, rather than each view hashing the name its own way.
 */
export function MemberAvatar({ user, className }: { user: User; className?: string }) {
  return (
    <Avatar className={cn('size-5 rounded-sm', className)}>
      <AvatarFallback
        className="rounded-sm text-[9px] font-medium text-black"
        style={{ backgroundColor: user.avatar_color }}
      >
        {user.initials}
      </AvatarFallback>
    </Avatar>
  );
}
