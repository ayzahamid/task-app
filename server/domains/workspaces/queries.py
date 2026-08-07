from uuid import UUID

from django.db.models import QuerySet

from domains.workspaces.models import WorkflowState, WorkflowTransition, Workspace


def workspaces_in(org) -> QuerySet[Workspace]:
    return Workspace.objects.live().filter(org=org)


def workspace_by_key(org, key: str) -> Workspace | None:
    return Workspace.objects.live().filter(org=org, key=key.upper()).first()


def states_of(workspace) -> QuerySet[WorkflowState]:
    return WorkflowState.objects.filter(workspace=workspace)


def state_by_id(workspace, state_id: UUID) -> WorkflowState | None:
    return WorkflowState.objects.filter(workspace=workspace, id=state_id).first()


def transitions_of(workspace) -> QuerySet[WorkflowTransition]:
    return WorkflowTransition.objects.filter(workspace=workspace).select_related(
        "from_state", "to_state"
    )


def transition_by_id(workspace, transition_id: UUID) -> WorkflowTransition | None:
    return (
        WorkflowTransition.objects.filter(workspace=workspace, id=transition_id)
        .select_related("from_state", "to_state")
        .first()
    )


def initial_state(workspace) -> WorkflowState | None:
    return WorkflowState.objects.filter(workspace=workspace, is_initial=True).first()


def can_move(from_state, to_state) -> bool:
    """Whether one state is allowed to become another.

    Staying put is always allowed, so saving a task without touching its state
    does not need a transition row for every state back to itself.
    """
    if from_state.pk == to_state.pk:
        return True

    return WorkflowTransition.objects.filter(from_state=from_state, to_state=to_state).exists()


def archived_workspace_by_key(org, key: str) -> Workspace | None:
    """Archived ones are filtered out everywhere else, so restoring needs its own way in."""
    return Workspace.objects.filter(org=org, key=key.upper(), archived_at__isnull=False).first()
