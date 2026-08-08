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
  restricted: boolean;
  /** Only meaningful when restricted. Empty means every workspace. */
  workspace_keys: string[];
  user: User;
};

export type MemberAccess = {
  restricted: boolean;
  workspace_keys: string[];
};

export type Session = {
  user: User;
  memberships: Membership[];
};

/** A session, plus which organisation the invite just let them into. */
export type Joined = Session & { joined_slug: string };

export type Invite = {
  id: string;
  code: string;
  email: string;
  role: OrgRole;
  restricted: boolean;
  max_uses: number;
  use_count: number;
  expires_at: string;
  revoked_at: string | null;
  is_usable: boolean;
};

export type Workspace = {
  id: string;
  name: string;
  key: string;
  description: string;
};

export type StateKind = 'backlog' | 'active' | 'blocked' | 'done' | 'cancelled';

export type WorkflowState = {
  id: string;
  name: string;
  kind: StateKind;
  color: string;
  position: number;
  is_initial: boolean;
};

export type Transition = {
  id: string;
  from_state_id: string;
  to_state_id: string;
};

export type Workflow = {
  states: WorkflowState[];
  transitions: Transition[];
};

export type StateBrief = {
  id: string;
  name: string;
  kind: StateKind;
  color: string;
};

export type Task = {
  id: string;
  key: string;
  title: string;
  description: string;
  parent_id: string | null;
  parent_key: string | null;
  depth: number;
  path: string;
  state: StateBrief;
  state_kind: StateKind;
  is_complete: boolean;
  completed_at: string | null;
  priority: number;
  start_date: string | null;
  due_date: string | null;
  assignee: Member | null;
  open_descendant_count: number;
  total_descendant_count: number;
  version: number;
};

export type MyTask = Task & { workspace_key: string };

/** Somebody in a workspace, with the name a comment uses to reach them. */
export type WorkspacePerson = {
  member: Member;
  /** Empty when two people share a handle, since it would then name nobody. */
  handle: string | null;
};

export type Comment = {
  id: string;
  body: string;
  /** Missing once the person who wrote it has left. */
  author: Member | null;
  mentions: Member[];
  created_at: string;
  edited_at: string | null;
};

export type PageInfo = {
  total: number;
  limit: number;
  offset: number;
  has_more: boolean;
};

/** One slice of a list, and enough to know whether to ask for more. */
export type Page<T> = {
  items: T[];
  page: PageInfo;
};

/**
 * A page of tasks also says how many tasks it describes.
 *
 * `page.total` counts the unit being paged, which is top level tasks, so it is
 * the wrong number to show somebody who asked how much work there is.
 */
export type TaskPage = Page<Task> & { total_tasks: number };
