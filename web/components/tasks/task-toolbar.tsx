'use client';

import { Search, X } from 'lucide-react';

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
import type { Member, WorkflowState } from '@/lib/types';

export type Filters = {
  text: string;
  assignee: string;
  priority: string;
  state: string;
  grouping: 'state' | 'tree';
  hideDone: boolean;
};

export const NO_FILTER = 'any';

export const EMPTY_FILTERS: Filters = {
  text: '',
  assignee: NO_FILTER,
  priority: NO_FILTER,
  state: NO_FILTER,
  grouping: 'state',
  hideDone: false,
};

export function isFiltering(filters: Filters): boolean {
  return (
    filters.text !== '' ||
    filters.assignee !== NO_FILTER ||
    filters.priority !== NO_FILTER ||
    filters.state !== NO_FILTER ||
    filters.hideDone
  );
}

type Props = {
  filters: Filters;
  onChange: (filters: Filters) => void;
  states: WorkflowState[];
  members: Member[];
  showing: number;
  total: number;
};

export function TaskToolbar({ filters, onChange, states, members, showing, total }: Props) {
  const set = (patch: Partial<Filters>) => onChange({ ...filters, ...patch });
  const filtering = isFiltering(filters);

  return (
    <div className="flex h-11 shrink-0 flex-wrap items-center gap-2 border-b bg-background px-4">
      <span className="relative">
        <Search className="absolute top-1.5 left-2 size-3.5 text-muted-foreground" />
        <Input
          value={filters.text}
          onChange={(event) => set({ text: event.target.value })}
          placeholder="Search titles"
          aria-label="Search titles"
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
        variant={filters.hideDone ? 'secondary' : 'ghost'}
        size="sm"
        onClick={() => set({ hideDone: !filters.hideDone })}
      >
        Hide finished
      </Button>

      {filtering ? (
        <>
          <span className="tabular text-muted-foreground">
            {showing} of {total}
          </span>
          <Button
            variant="ghost"
            size="icon-xs"
            aria-label="Clear filters"
            onClick={() => onChange({ ...EMPTY_FILTERS, grouping: filters.grouping })}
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
          value={filters.grouping}
          onValueChange={(value) =>
            set({ grouping: (value ?? 'state') as Filters['grouping'] })
          }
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
