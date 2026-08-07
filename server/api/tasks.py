from datetime import date, datetime
from uuid import UUID

from ninja import Router, Schema, Status

from api.access import current_member, current_workspace
from api.schemas import MemberOut
from domains.identity.queries import member_by_id
from domains.tasks import operations as tasks
from domains.tasks.models import Task
from domains.tasks.queries import task_by_key, tasks_across, tasks_in
from domains.workspaces.models import Workspace
from domains.workspaces.queries import workspaces_for
from realtime.events import TASKS, publish
from shared.errors import Invalid, NotFound

router = Router()


class StateBrief(Schema):
    id: UUID
    name: str
    kind: str
    color: str


class TaskOut(Schema):
    id: UUID
    key: str
    title: str
    description: str

    parent_id: UUID | None
    depth: int
    path: str

    state: StateBrief
    state_kind: str
    is_complete: bool
    completed_at: datetime | None

    priority: int
    start_date: date | None
    due_date: date | None

    assignee: MemberOut | None
    open_descendant_count: int
    total_descendant_count: int
    version: int


class TaskIn(Schema):
    title: str
    description: str = ""
    parent_key: str | None = None
    state_id: UUID | None = None
    assignee_id: UUID | None = None
    priority: int = 2
    start_date: date | None = None
    due_date: date | None = None


class TaskPatch(Schema):
    title: str | None = None
    description: str | None = None
    priority: int | None = None
    start_date: date | None = None
    due_date: date | None = None
    clear_dates: bool = False


class StateIn(Schema):
    state_id: UUID


class AssigneeIn(Schema):
    assignee_id: UUID | None = None


class ParentIn(Schema):
    parent_key: str | None = None


def find_task(workspace: Workspace, key: str) -> Task:
    task = task_by_key(workspace, key)
    if task is None:
        raise NotFound("No such task.")
    return task


def find_parent(workspace: Workspace, key: str | None) -> Task | None:
    return None if not key else find_task(workspace, key)


def find_assignee(member, assignee_id: UUID | None):
    if assignee_id is None:
        return None
    assignee = member_by_id(member.org, assignee_id)
    if assignee is None:
        raise Invalid("That person is not in this organisation.", field="assignee_id")
    return assignee


class MyTaskOut(TaskOut):
    """A task seen from outside its workspace, so it has to say which one."""

    workspace_key: str

    @staticmethod
    def resolve_workspace_key(task) -> str:
        return task.workspace.key


@router.get("/{slug}/tasks", response=list[MyTaskOut])
def list_my_tasks(request, slug: str, mine: bool = True, open_only: bool = True):
    """Work from every workspace this person can see, newest deadline first.

    Restricted members only ever get their own workspaces here, because the
    query starts from what they are allowed to see rather than filtering after.
    """
    member = current_member(request, slug)
    found = tasks_across(workspaces_for(member))

    if mine:
        found = found.filter(assignee=member)
    if open_only:
        found = found.exclude(state_kind__in=("done", "cancelled"))

    return list(found)


@router.get("/{slug}/workspaces/{key}/tasks", response=list[TaskOut])
def list_tasks(request, slug: str, key: str):
    """Everything in the workspace, ordered by path so the tree reads top down.

    TODO: unbounded. Fine for the sizes here, wrong past a few thousand. Needs a
    keyset page on (path, id), and the tree view needs a plan for what a page
    boundary means halfway down a branch.
    """
    workspace, _ = current_workspace(request, slug, key)
    return list(tasks_in(workspace))


@router.post("/{slug}/workspaces/{key}/tasks", response={201: TaskOut})
def create_task(request, slug: str, key: str, payload: TaskIn):
    workspace, member = current_workspace(request, slug, key)
    task = tasks.create(
        actor=member,
        workspace=workspace,
        title=payload.title,
        description=payload.description,
        parent=find_parent(workspace, payload.parent_key),
        assignee=find_assignee(member, payload.assignee_id),
        state=tasks.resolve_state(workspace, payload.state_id) if payload.state_id else None,
        priority=payload.priority,
        start_date=payload.start_date,
        due_date=payload.due_date,
    )
    publish(workspace=workspace, scope=TASKS, actor=member, task_key=task.key)
    return Status(201, task)


@router.get("/{slug}/workspaces/{key}/tasks/{task_key}", response=TaskOut)
def read_task(request, slug: str, key: str, task_key: str):
    workspace, _ = current_workspace(request, slug, key)
    return find_task(workspace, task_key)


@router.patch("/{slug}/workspaces/{key}/tasks/{task_key}", response=TaskOut)
def patch_task(request, slug: str, key: str, task_key: str, payload: TaskPatch):
    workspace, member = current_workspace(request, slug, key)
    task = tasks.update(
        actor=member,
        task=find_task(workspace, task_key),
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        start_date=payload.start_date,
        due_date=payload.due_date,
        clear_dates=payload.clear_dates,
    )
    publish(workspace=workspace, scope=TASKS, actor=member, task_key=task.key)
    return task


@router.post("/{slug}/workspaces/{key}/tasks/{task_key}/state", response=TaskOut)
def move_task(request, slug: str, key: str, task_key: str, payload: StateIn):
    workspace, member = current_workspace(request, slug, key)
    task = tasks.move_to_state(
        actor=member,
        task=find_task(workspace, task_key),
        state=tasks.resolve_state(workspace, payload.state_id),
    )
    publish(workspace=workspace, scope=TASKS, actor=member, task_key=task.key)
    return task


@router.post("/{slug}/workspaces/{key}/tasks/{task_key}/assignee", response=TaskOut)
def assign_task(request, slug: str, key: str, task_key: str, payload: AssigneeIn):
    workspace, member = current_workspace(request, slug, key)
    task = tasks.assign(
        actor=member,
        task=find_task(workspace, task_key),
        assignee=find_assignee(member, payload.assignee_id),
    )
    publish(workspace=workspace, scope=TASKS, actor=member, task_key=task.key)
    return task


@router.post("/{slug}/workspaces/{key}/tasks/{task_key}/parent", response=TaskOut)
def reparent_task(request, slug: str, key: str, task_key: str, payload: ParentIn):
    workspace, member = current_workspace(request, slug, key)
    task = tasks.reparent(
        actor=member,
        task=find_task(workspace, task_key),
        parent=find_parent(workspace, payload.parent_key),
    )
    publish(workspace=workspace, scope=TASKS, actor=member, task_key=task.key)
    return task


@router.delete("/{slug}/workspaces/{key}/tasks/{task_key}", response={200: dict})
def delete_task(request, slug: str, key: str, task_key: str, promote_children: bool = False):
    """Deleting a branch asks what happens to what is inside it.

    `promote_children=true` keeps them and moves them up a level. Otherwise the
    whole branch goes.
    """
    workspace, member = current_workspace(request, slug, key)
    removed = tasks.delete(
        actor=member, task=find_task(workspace, task_key), promote_children=promote_children
    )
    publish(workspace=workspace, scope=TASKS, actor=member)
    return {"removed": removed}
