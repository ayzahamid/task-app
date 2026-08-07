'use client';

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import type { OrgRole } from '@/lib/types';

type Props = {
  name: string;
  value?: OrgRole;
  options: OrgRole[];
  onChange?: (role: OrgRole) => void;
};

export function RoleSelect({ name, value, options, onChange }: Props) {
  return (
    <Select
      name={name}
      value={value}
      onValueChange={(next) => onChange?.((next ?? value) as OrgRole)}
    >
      <SelectTrigger size="sm" className="h-7 w-[104px] capitalize">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {options.map((role) => (
          <SelectItem key={role} value={role} className="capitalize">
            {role}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
