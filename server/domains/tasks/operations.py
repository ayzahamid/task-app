from datetime import date

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from domains.identity.models import OrgMember, OrgRole
from domains.tasks.emails import send_assignment
from domains.tasks.models import MAX_DEPTH, PRIORITIES, Task, segment
from domains.tasks.queries import ancestors_of, children_of, subtree_of
from domains.workspaces import operations as workflow
from domains.workspaces.models import CLOSED_KINDS, StateKind, WorkflowState, Workspace
from domains.workspaces.queries import initial_state, state_by_id, workspaces_for
from shared.errors import Conflict, Invalid, NotAllowed, NotFound

PRIORITY_VALUES = {value for value, _ in PRIORITIES}


def require_contributor(actor: OrgMember, what: str) -> None:
    """A guest reads a workspace and comments in it. It does not change the work.

    Checked here rather than at the route, so a new caller cannot reach these
    without handing over somebody to check.
    """
    if not actor.at_least(OrgRole.MEMBER):
        raise NotAllowed(f"A guest cannot {what}.")


def refresh_rollups(workspace: Workspace, paths: list[str]) -> None:
    """Recount what sits under each of the given paths.

    Recounting rather than nudging a counter up and down, because a counter
    that drifts is worse than one query per ancestor and there are at most four
    of them.

    The ancestor row is locked before it is counted. Two people finishing two
    siblings at once would otherwise both count before either committed, both
    see the other still open, and the later write would put back a number that
    was already wrong. It stays wrong: the parent then fails its own check
    constraint on the way to Done and nothing in the app can talk it round.

    Shortest path first, so two transactions touching the same branch always
    take its rows in the same order and queue instead of deadlocking.
    """
    for path in sorted(paths):
        ancestor = (
            Task.objects.select_for_update().filter(workspace=workspace, path=path).first()
        )
        if ancestor is None:
            continue

        totals = (
            Task.objects.alive()
            .filter(workspace=workspace, path__startswith=f"{path}.")
            .aggregate(
                total=Count("id"),
                still_open=Count("id", filter=~Q(state_kind__in=CLOSED_KINDS)),
            )
        )

        Task.objects.filter(workspace=workspace, path=path).update(
            total_descendant_count=totals["total"],
            open_descendant_count=totals["still_open"],
        )


def refresh_above(task: Task) -> None:
    refresh_rollups(task.workspace, task.ancestor_paths)


def check_dates(start: date | None, due: date | None) -> None:
    if start and due and due < start:
        raise Invalid("A due date cannot be before the start date.", field="due_date")


def check_fits_inside_parent(parent: Task | None, due: date | None) -> None:
    """A subtask due after the thing it belongs to makes no sense.

    Cross row, so it cannot be a constraint. It lives here with a test rather
    than being pretended about.
    """
    if parent and parent.due_date and due and due > parent.due_date:
        raise Invalid(
            f"{parent.key} is due on {parent.due_date}, so this cannot be due after that.",
            field="due_date",
        )


def check_assignee(workspace: Workspace, assignee: OrgMember | None) -> None:
    if assignee is None:
        return
    if assignee.org_id != workspace.org_id or not assignee.is_active:
        raise Invalid("That person is not in this organisation.", field="assignee_id")
    # Somebody restricted to other workspaces would be handed work they cannot
    # open, and told about it by email.
    if not workspaces_for(assignee).filter(pk=workspace.pk).exists():
        raise Invalid("That person cannot see this workspace.", field="assignee_id")


def check_ancestors_are_open(task: Task) -> None:
    """Refuse to reopen work that sits inside something already finished.

    Without this the rollup would push an ancestor past the check constraint and
    the caller would get an integrity error instead of a sentence. Reopening the
    parent is a workflow move somebody has to make deliberately, so it is not
    done for them.
    """
    finished = ancestors_of(task).filter(state_kind=StateKind.DONE).order_by("depth").first()
    if finished is not None:
        raise Conflict(
            f"{finished.key} is finished. Reopen that before reopening work inside it.",
            field="state_id",
        )


def check_open_children_before_closing(task: Task, kind: str) -> None:
    """Refuse to finish a parent that still has open work inside it.

    The database enforces this too. This is the readable version, and it names
    what is in the way.
    """
    if kind != StateKind.DONE:
        return

    open_now = subtree_of(task).exclude(state_kind__in=CLOSED_KINDS).count()
    if open_now:
        raise Conflict(
            f"{task.key} has {open_now} unfinished "
            f"{'subtask' if open_now == 1 else 'subtasks'} inside it.",
            field="state_id",
        )


@transaction.atomic
def create(
    *,
    actor: OrgMember,
    workspace: Workspace,
    title: str,
    description: str = "",
    parent: Task | None = None,
    assignee: OrgMember | None = None,
    state: WorkflowState | None = None,
    priority: int = 2,
    start_date: date | None = None,
    due_date: date | None = None,
    notify: bool = True,
) -> Task:
    require_contributor(actor, "create tasks")

    title = title.strip()
    if not title:
        raise Invalid("Give the task a title.", field="title")
    if priority not in PRIORITY_VALUES:
        raise Invalid("That is not a priority.", field="priority")

    if parent is not None:
        if parent.workspace_id != workspace.pk:
            raise Invalid("That parent is in another workspace.", field="parent_id")
        if parent.depth >= MAX_DEPTH:
            raise Conflict(
                f"{parent.key} is already {MAX_DEPTH + 1} levels deep, which is as far as "
                "tasks nest.",
                field="parent_id",
            )
        if parent.state_kind == StateKind.DONE:
            raise Conflict(
                f"{parent.key} is finished. Reopen it before putting work inside it.",
                field="parent_id",
            )

    check_dates(start_date, due_date)
    check_fits_inside_parent(parent, due_date)
    check_assignee(workspace, assignee)

    # Creating in a particular state is not a move, so the transition rules do
    # not apply. There is no state being left. Rules govern what a task may
    # become, not where it may begin.
    if state is None:
        state = initial_state(workspace)
        if state is None:
            raise Conflict("This workspace has no starting state.")
    elif state.workspace_id != workspace.pk:
        raise Invalid("That state belongs to another workspace.", field="state_id")

    number = workflow.next_task_number(workspace)
    own = segment(number)

    task = Task.objects.create(
        workspace=workspace,
        number=number,
        key=workflow.task_key(workspace, number),
        title=title,
        description=description.strip(),
        parent=parent,
        path=f"{parent.path}.{own}" if parent else own,
        depth=(parent.depth + 1) if parent else 0,
        state=state,
        state_kind=state.kind,
        completed_at=timezone.now() if state.kind in CLOSED_KINDS else None,
        priority=priority,
        start_date=start_date,
        due_date=due_date,
        assignee=assignee,
        created_by=actor,
    )

    refresh_above(task)

    if assignee is not None and notify:
        send_assignment(task=task, assignee=assignee, actor=actor)
    return task


@transaction.atomic
def update(
    *,
    actor: OrgMember,
    task: Task,
    title: str | None = None,
    description: str | None = None,
    priority: int | None = None,
    start_date: date | None = None,
    due_date: date | None = None,
    clear_dates: bool = False,
) -> Task:
    require_contributor(actor, "change a task")

    changed: list[str] = []

    if title is not None:
        title = title.strip()
        if not title:
            raise Invalid("Give the task a title.", field="title")
        task.title = title
        changed.append("title")

    if description is not None:
        task.description = description.strip()
        changed.append("description")

    if priority is not None:
        if priority not in PRIORITY_VALUES:
            raise Invalid("That is not a priority.", field="priority")
        task.priority = priority
        changed.append("priority")

    if clear_dates:
        task.start_date = task.due_date = None
        changed += ["start_date", "due_date"]
    else:
        if start_date is not None:
            task.start_date = start_date
            changed.append("start_date")
        if due_date is not None:
            task.due_date = due_date
            changed.append("due_date")

    check_dates(task.start_date, task.due_date)
    check_fits_inside_parent(task.parent, task.due_date)

    if changed:
        task.version += 1
        task.save(update_fields=[*changed, "version", "updated_at"])
    return task


@transaction.atomic
def assign(
    *,
    actor: OrgMember,
    task: Task,
    assignee: OrgMember | None,
    notify: bool = True,
) -> Task:
    require_contributor(actor, "give work to somebody")
    check_assignee(task.workspace, assignee)

    changed = task.assignee_id != (assignee.pk if assignee else None)
    task.assignee = assignee
    task.version += 1
    task.save(update_fields=["assignee", "version", "updated_at"])

    if changed and assignee is not None and notify:
        send_assignment(task=task, assignee=assignee, actor=actor)
    return task


@transaction.atomic
def move_to_state(*, actor: OrgMember, task: Task, state: WorkflowState) -> Task:
    """Move a task, provided the workflow allows it and nothing inside is open."""
    require_contributor(actor, "move a task")

    if state.workspace_id != task.workspace_id:
        raise Invalid("That state belongs to another workspace.", field="state_id")

    workflow.check_move(task.state, state)

    was_closed = task.state_kind in CLOSED_KINDS
    now_closed = state.kind in CLOSED_KINDS

    if now_closed:
        check_open_children_before_closing(task, state.kind)
    elif was_closed:
        check_ancestors_are_open(task)

    task.state = state
    task.state_kind = state.kind
    if now_closed and not was_closed:
        task.completed_at = timezone.now()
    elif not now_closed:
        task.completed_at = None

    task.version += 1
    task.save(update_fields=["state", "state_kind", "completed_at", "version", "updated_at"])

    if was_closed != now_closed:
        refresh_above(task)
    return task


@transaction.atomic
def reparent(*, actor: OrgMember, task: Task, parent: Task | None) -> Task:
    """Move a task, and everything under it, somewhere else in the tree."""
    require_contributor(actor, "move a task")

    if parent is not None:
        if parent.workspace_id != task.workspace_id:
            raise Invalid("That parent is in another workspace.", field="parent_id")
        if parent.pk == task.pk:
            raise Invalid("A task cannot be inside itself.", field="parent_id")
        if parent.path.startswith(f"{task.path}."):
            raise Conflict(
                f"{parent.key} is already inside {task.key}, so it cannot also contain it.",
                field="parent_id",
            )
        if parent.state_kind == StateKind.DONE and subtree_of(task).open().exists():
            raise Conflict(
                f"{parent.key} is finished, so unfinished work cannot be moved into it.",
                field="parent_id",
            )

        own_height = subtree_height(task)
        if parent.depth + 1 + own_height > MAX_DEPTH:
            raise Conflict(
                f"Moving {task.key} there would nest tasks more than {MAX_DEPTH + 1} deep.",
                field="parent_id",
            )

    old_path = task.path
    old_ancestors = task.ancestor_paths
    new_path = f"{parent.path}.{segment(task.number)}" if parent else segment(task.number)

    if new_path == old_path:
        return task

    shift = (parent.depth + 1 if parent else 0) - task.depth
    moved = list(subtree_of(task))

    task.parent = parent
    task.path = new_path
    task.depth += shift
    task.version += 1
    task.save(update_fields=["parent", "path", "depth", "version", "updated_at"])

    for descendant in moved:
        descendant.path = new_path + descendant.path[len(old_path) :]
        descendant.depth += shift
    if moved:
        Task.objects.bulk_update(moved, ["path", "depth"])

    # Both ends of the move need recounting: where it left and where it landed.
    refresh_rollups(task.workspace, old_ancestors)
    refresh_above(task)
    return task


def subtree_height(task: Task) -> int:
    """How many levels sit below this task. Zero when it is a leaf."""
    deepest = subtree_of(task).order_by("-depth").values_list("depth", flat=True).first()
    return 0 if deepest is None else deepest - task.depth


@transaction.atomic
def delete(*, actor: OrgMember, task: Task, promote_children: bool = False) -> int:
    """Remove a task, deciding what happens to what was inside it.

    A task with children forces the choice rather than guessing. Deleting is
    soft, so the tree can be put back and history still resolves.
    """
    require_contributor(actor, "delete a task")

    ancestors = task.ancestor_paths

    if promote_children:
        # Everything inside moves up to where this task was, then only this
        # task goes.
        for child in list(children_of(task)):
            reparent(actor=actor, task=child, parent=task.parent)
        doomed = []
    else:
        doomed = list(subtree_of(task))

    Task.objects.filter(pk__in=[task.pk, *(t.pk for t in doomed)]).update(
        deleted_at=timezone.now()
    )
    refresh_rollups(task.workspace, ancestors)
    return 1 + len(doomed)


def resolve_state(workspace: Workspace, state_id) -> WorkflowState:
    state = state_by_id(workspace, state_id)
    if state is None:
        raise NotFound("No such state.")
    return state
