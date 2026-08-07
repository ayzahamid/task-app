export type User = {
  id: string;
  email: string;
  display_name: string;
  avatar_color: string;
  initials: string;
};

export type Org = {
  id: string;
  name: string;
  slug: string;
};

export type OrgRole = 'owner' | 'admin' | 'member' | 'guest';

export type Membership = {
  id: string;
  role: OrgRole;
  org: Org;
};

export type Member = {
  id: string;
  role: OrgRole;
  user: User;
};

export type Session = {
  user: User;
  memberships: Membership[];
};

export type Invite = {
  id: string;
  code: string;
  email: string;
  role: OrgRole;
  max_uses: number;
  use_count: number;
  expires_at: string;
  revoked_at: string | null;
  is_usable: boolean;
};
