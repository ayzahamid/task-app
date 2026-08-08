'use client';

import { LoaderCircle, Search, X } from 'lucide-react';

import { AssigneePicker, PRIORITIES, UNASSIGNED } from '@/components/tasks/pickers';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { isFiltering, NO_FILTER, type Filters } from '@/lib/task-filters';
import type { Member, WorkflowState } from '@/lib/types';

export type Grouping = 'state' | 'tree';

type Props = {
  filters: Filters;
  onChange: (patch: Partial<Filters>) => void;
  onClear: () => void;
  grouping: Grouping;
  onGrouping: (grouping: Grouping) => void;
  states: WorkflowState[];
  members: Member[];
  showing: number;
  total: number;
  loading: boolean;
};

export function TaskToolbar({
  filters,
  onChange: set,
  onClear,
  grouping,
  onGrouping,
  states,
  members,
  showing,
  total,
  loading,
}: Props) {
  const filtering = isFiltering(filters);

  return (
    <div className="flex h-11 shrink-0 flex-wrap items-center gap-2 border-b bg-background px-4">
      <span className="relative">
        <Search className="absolute top-1.5 left-2 size-3.5 text-muted-foreground" />
        <Input
          value={filters.text}
          onChange={(event) => set({ text: event.target.value })}
          placeholder="Search tasks"
          aria-label="Search tasks"
          className="h-7 w-56 pl-7"
        />
      </span>

      <Select
        items={[
          { value: NO_FILTER, label: 'Any state' },
          ...states.map((state) => ({ value: state.id, label: state.name })),
        ]}
        value={filters.state}
        onValueChange={(value) => set({ state: value ?? NO_FILTER })}
      >
        <SelectTrigger size="sm" className="h-7 w-32">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={NO_FILTER}>Any state</SelectItem>
          {states.map((state) => (
            <SelectItem key={state.id} value={state.id}>
              {state.name}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>

      <AssigneePicker
        name="filter-assignee"
        members={members}
        value={filters.assignee === NO_FILTER ? UNASSIGNED : filters.assignee}
        emptyLabel="Anyone"
        onChange={(value) => set({ assignee: value === UNASSIGNED ? NO_FILTER : value })}
        className="h-7 w-36"
      />

      <Select
        items={[
          { value: NO_FILTER, label: 'Any priority' },
          ...PRIORITIES.map(({ value, label }) => ({ value, label })),
        ]}
        value={filters.priority}
        onValueChange={(value) => set({ priority: value ?? NO_FILTER })}
      >
        <SelectTrigger size="sm" className="h-7 w-32">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={NO_FILTER}>Any priority</SelectItem>
          {PRIORITIES.map((option) => (
            <SelectItem key={option.value} value={option.value}>
              {option.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>

      <Button
        variant={filters.openOnly ? 'secondary' : 'ghost'}
        size="sm"
        onClick={() => set({ openOnly: !filters.openOnly })}
      >
        Hide finished
      </Button>

      {loading ? (
        <LoaderCircle className="size-3.5 animate-spin text-muted-foreground" />
      ) : null}

      {filtering ? (
        <>
          <span className="tabular text-muted-foreground">
            {showing === total ? `${total} found` : `${showing} of ${total}`}
          </span>
          <Button
            variant="ghost"
            size="icon-xs"
            aria-label="Clear filters"
            onClick={onClear}
          >
            <X />
          </Button>
        </>
      ) : null}

      <span className="ml-auto flex items-center gap-1">
        <span className="text-muted-foreground">Group by</span>
        <Select
          items={[
            { value: 'state', label: 'State' },
            { value: 'tree', label: 'Tree' },
          ]}
          value={grouping}
          onValueChange={(value) => onGrouping((value ?? 'state') as Grouping)}
        >
          <SelectTrigger size="sm" className="h-7 w-24">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="state">State</SelectItem>
            <SelectItem value="tree">Tree</SelectItem>
          </SelectContent>
        </Select>
      </span>
    </div>
  );
}
