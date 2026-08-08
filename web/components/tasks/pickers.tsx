'use client';

import { useFormStatus } from 'react-dom';

import { MemberAvatar } from '@/components/org/member-avatar';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import type { Member, WorkflowState } from '@/lib/types';
import { cn } from '@/lib/utils';

export const PRIORITIES = [
  { value: '0', label: 'P0 Now', tone: 'bg-p0', text: 'text-p0' },
  { value: '1', label: 'P1 High', tone: 'bg-p1', text: 'text-p1' },
  { value: '2', label: 'P2 Normal', tone: 'bg-p2', text: 'text-p2' },
  { value: '3', label: 'P3 Low', tone: 'bg-p3', text: 'text-p3' },
  { value: '4', label: 'P4 Someday', tone: 'bg-p4', text: 'text-p4' },
];

/** Four stacked bars, tallest at P0, so urgency reads without the label. */
export function PriorityMark({ priority }: { priority: number }) {
  const level = PRIORITIES[priority];

  return (
    <span className="flex h-3 shrink-0 items-end gap-px" aria-hidden>
      {[3, 5, 7, 9].map((height, step) => (
        <span
          key={height}
          className={cn('w-0.5 rounded-xs', step <= 3 - priority ? level?.tone : 'bg-border')}
          style={{ height }}
        />
      ))}
    </span>
  );
}

export const UNASSIGNED = 'none';

/**
 * Base UI resolves the label shown in a closed select from `items`, not from
 * the markup inside each option. Without it every trigger reads back a raw id,
 * so each picker here builds that map alongside its options.
 */
function itemsFrom(options: { value: string; label: string }[]) {
  return options.map(({ value, label }) => ({ value, label }));
}

type Common = {
  name: string;
  value?: string;
  onChange?: (value: string) => void;
  className?: string;
  size?: 'sm' | 'default';
  ghost?: boolean;
};

function triggerClasses(ghost?: boolean, className?: string) {
  return cn(
    ghost && 'border-transparent bg-transparent shadow-none hover:bg-secondary',
    className,
  );
}

/**
 * Dims a control while the form around it is saving.
 *
 * Only meaningful inside a form, which every one of these pickers is when it
 * saves on change. Outside one it reports nothing and changes nothing.
 */
function useSaving(): string | undefined {
  const { pending } = useFormStatus();
  return pending ? 'pointer-events-none opacity-60' : undefined;
}

export function StatePicker({
  states,
  name,
  value,
  onChange,
  className,
  size = 'sm',
  ghost,
}: Common & { states: WorkflowState[] }) {
  const saving = useSaving();
  const options = states.map((state) => ({ value: state.id, label: state.name }));

  return (
    <Select
      items={itemsFrom(options)}
      name={name}
      value={value}
      onValueChange={(next) => onChange?.(next ?? '')}
    >
      <SelectTrigger size={size} className={triggerClasses(ghost, cn(className, saving))}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {states.map((state) => (
          <SelectItem key={state.id} value={state.id}>
            <span className="flex items-center gap-2">
              <span
                className="size-1.5 shrink-0 rounded-full"
                style={{ background: state.color }}
              />
              {state.name}
            </span>
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

export function AssigneePicker({
  members,
  name,
  value,
  onChange,
  className,
  size = 'sm',
  ghost,
  emptyLabel = 'Unassigned',
  current,
}: Common & { members: Member[]; emptyLabel?: string; current?: Member | null }) {
  const saving = useSaving();

  // Whoever holds this task, even if they are no longer somebody it could be
  // handed to. Without them the trigger has no label and shows a raw id.
  const listed = current && !members.some((m) => m.id === current.id) ? [current] : [];
  const shown = [...members, ...listed];

  const options = [
    { value: UNASSIGNED, label: emptyLabel },
    ...shown.map((member) => ({ value: member.id, label: member.user.display_name })),
  ];

  return (
    <Select
      items={itemsFrom(options)}
      name={name}
      value={value ?? UNASSIGNED}
      onValueChange={(next) => onChange?.(next ?? '')}
    >
      <SelectTrigger size={size} className={triggerClasses(ghost, cn(className, saving))}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value={UNASSIGNED}>
          <span className="text-muted-foreground">{emptyLabel}</span>
        </SelectItem>
        {shown.map((member) => (
          <SelectItem key={member.id} value={member.id}>
            <span className="flex items-center gap-2">
              <MemberAvatar user={member.user} className="size-4" />
              {member.user.display_name}
            </span>
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

export function PriorityPicker({ name, value, onChange, className, size = 'sm', ghost }: Common) {
  const saving = useSaving();

  return (
    <Select
      items={itemsFrom(PRIORITIES)}
      name={name}
      value={value}
      onValueChange={(next) => onChange?.(next ?? '')}
    >
      <SelectTrigger size={size} className={triggerClasses(ghost, cn(className, saving))}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {PRIORITIES.map((option) => (
          <SelectItem key={option.value} value={option.value}>
            <span className="flex items-center gap-2">
              <PriorityMark priority={Number(option.value)} />
              {option.label}
            </span>
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
