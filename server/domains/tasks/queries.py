from uuid import UUID

from django.db.models import Q, QuerySet

from domains.tasks.models import Task
from domains.workspaces.models import CLOSED_KINDS


def tasks_in(workspace) -> QuerySet[Task]:
    return Task.objects.alive().filter(workspace=workspace).with_related()


def task_by_key(workspace, key: str) -> Task | None:
    return (
        Task.objects.alive().filter(workspace=workspace, key=key.upper()).with_related().first()
    )


def task_by_id(workspace, task_id: UUID) -> Task | None:
    return Task.objects.alive().filter(workspace=workspace, id=task_id).with_related().first()


def search(
    workspace,
    *,
    text: str = "",
    state_id=None,
    assignee_id=None,
    priority: int | None = None,
    open_only: bool = False,
) -> QuerySet[Task]:
    """The tasks in a workspace that match what was asked for.

    Filtering happens here rather than in the browser because the browser only
    ever holds one page. A search that only looked at what had been scrolled to
    would quietly answer the wrong question.
    """
    found = tasks_in(workspace)

    if text:
        found = found.filter(Q(title__icontains=text) | Q(description__icontains=text))
    if state_id:
        found = found.filter(state_id=state_id)
    if assignee_id:
        found = found.filter(assignee_id=assignee_id)
    if priority is not None:
        found = found.filter(priority=priority)
    if open_only:
        found = found.exclude(state_kind__in=CLOSED_KINDS)

    return found


def roots_in(workspace) -> QuerySet[Task]:
    return tasks_in(workspace).roots()


def branches_under(workspace, roots) -> QuerySet[Task]:
    """A set of top level tasks and everything inside them.

    This is what makes a page of a tree hold together. Paging the flat list
    would sooner or later put a subtask on one page and its parent on another,
    and then the indentation is describing something the reader cannot see.
    """
    paths = [root.path for root in roots]
    if not paths:
        return tasks_in(workspace).none()

    inside = Q(pk__in=[root.pk for root in roots])
    for path in paths:
        inside |= Q(path__startswith=f"{path}.")

    return tasks_in(workspace).filter(inside)


def children_of(task) -> QuerySet[Task]:
    return Task.objects.alive().filter(parent=task).with_related()


def subtree_of(task) -> QuerySet[Task]:
    """Everything under a task, not counting the task itself."""
    return Task.objects.alive().filter(
        workspace_id=task.workspace_id, path__startswith=f"{task.path}."
    )


def ancestors_of(task) -> QuerySet[Task]:
    return Task.objects.filter(workspace_id=task.workspace_id, path__in=task.ancestor_paths)


def tasks_in_state(state) -> QuerySet[Task]:
    return Task.objects.alive().filter(state=state)


def tasks_across(workspaces) -> QuerySet[Task]:
    """Open work from several workspaces at once, for the cross workspace views."""
    return (
        Task.objects.alive()
        .filter(workspace__in=workspaces)
        .with_related()
        .select_related("workspace")
        .order_by("due_date", "priority", "path")
    )
