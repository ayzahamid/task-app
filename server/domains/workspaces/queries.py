from uuid import UUID

from django.db.models import Q, QuerySet

from domains.identity.models import OrgMember, OrgRole
from domains.identity.queries import members_of
from domains.workspaces.models import (
    WorkflowState,
    WorkflowTransition,
    Workspace,
    WorkspaceAccess,
)


def workspaces_in(org) -> QuerySet[Workspace]:
    """Every live workspace, regardless of who is asking."""
    return Workspace.objects.live().filter(org=org)


def workspaces_for(member) -> QuerySet[Workspace]:
    """The ones this person is allowed to see.

    Everything, unless they are restricted, in which case only what has been
    granted to them.
    """
    workspaces = workspaces_in(member.org)
    if member.sees_every_workspace:
        return workspaces

    return workspaces.filter(grants__member=member)


def members_who_see(workspace) -> QuerySet[OrgMember]:
    """Everybody allowed to open this workspace.

    The same rule as workspaces_for read from the other end. Anywhere somebody
    is about to be told about work here, this is the list they have to be on,
    or the message points them at a page that will turn them away.

    Written as a filter rather than a loop over sees_every_workspace because
    that one is a property on the row, and this has to stay a query.
    """
    return (
        members_of(workspace.org)
        .filter(
            Q(restricted=False)
            | Q(role__in=[OrgRole.OWNER, OrgRole.ADMIN])
            | Q(workspace_grants__workspace=workspace)
        )
        .distinct()
    )


def workspaces_by_keys(org, keys: list[str]) -> list[Workspace]:
    """The live workspaces named by these keys, or nothing if one is missing.

    All or none, because a partial match would silently grant access to fewer
    workspaces than the caller asked for.
    """
    wanted = {key.upper() for key in keys}
    if not wanted:
        return []

    found = list(workspaces_in(org).filter(key__in=wanted))
    return found if len(found) == len(wanted) else []


def keys_of(workspace_ids) -> list[str]:
    return list(Workspace.objects.filter(id__in=workspace_ids).values_list("key", flat=True))


def workspace_by_key(org, key: str) -> Workspace | None:
    return Workspace.objects.live().filter(org=org, key=key.upper()).first()


def visible_workspace(member, key: str) -> Workspace | None:
    """A workspace this person may open, or nothing.

    Returning nothing for one they simply cannot see means the API answers 404
    rather than 403, so a restricted member cannot map what else exists.
    """
    return workspaces_for(member).filter(key=key.upper()).first()


def granted_workspace_ids(member) -> list:
    return list(
        WorkspaceAccess.objects.filter(member=member).values_list("workspace_id", flat=True)
    )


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
