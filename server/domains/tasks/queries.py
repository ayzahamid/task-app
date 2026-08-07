from uuid import UUID

from django.db.models import QuerySet

from domains.tasks.models import Task


def tasks_in(workspace) -> QuerySet[Task]:
    return Task.objects.alive().filter(workspace=workspace).with_related()


def task_by_key(workspace, key: str) -> Task | None:
    return (
        Task.objects.alive().filter(workspace=workspace, key=key.upper()).with_related().first()
    )


def task_by_id(workspace, task_id: UUID) -> Task | None:
    return Task.objects.alive().filter(workspace=workspace, id=task_id).with_related().first()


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
