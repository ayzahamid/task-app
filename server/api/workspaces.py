from uuid import UUID

from ninja import Router, Schema, Status

from api.access import current_member, current_workspace
from api.schemas import MemberOut
from domains.comments.mentions import unique_handles
from domains.workspaces import operations as workspaces
from domains.workspaces.models import WorkflowState, Workspace
from domains.workspaces.queries import (
    archived_workspace_by_key,
    members_who_see,
    state_by_id,
    states_of,
    transition_by_id,
    transitions_of,
    workspaces_for,
)
from realtime.events import WORKFLOW, publish
from shared.errors import NotFound

router = Router()


class StateOut(Schema):
    id: UUID
    name: str
    kind: str
    color: str
    position: int
    is_initial: bool


class TransitionOut(Schema):
    id: UUID
    from_state_id: UUID
    to_state_id: UUID


class WorkspaceOut(Schema):
    id: UUID
    name: str
    key: str
    description: str


class WorkspaceMemberOut(Schema):
    """Somebody in this workspace, and the name a comment uses to reach them.

    The handle is empty when two people share one, since it would then resolve
    to nobody.
    """

    member: MemberOut
    handle: str | None


class WorkflowOut(Schema):
    """The states and the legal moves between them, which only mean anything together."""

    states: list[StateOut]
    transitions: list[TransitionOut]


class WorkspaceIn(Schema):
    name: str
    key: str = ""
    description: str = ""


class WorkspacePatch(Schema):
    name: str | None = None
    description: str | None = None


class StateIn(Schema):
    name: str
    kind: str
    color: str = "#8b98a9"


class StatePatch(Schema):
    name: str | None = None
    kind: str | None = None
    color: str | None = None


class OrderIn(Schema):
    state_ids: list[UUID]


class MoveIn(Schema):
    from_state_id: UUID
    to_state_id: UUID


def archived_workspace(org, key: str) -> Workspace:
    workspace = archived_workspace_by_key(org, key)
    if workspace is None:
        raise NotFound("No such archived workspace.")
    return workspace


def find_state(workspace: Workspace, state_id: UUID) -> WorkflowState:
    state = state_by_id(workspace, state_id)
    if state is None:
        raise NotFound("No such state.")
    return state


@router.get("/{slug}/workspaces", response=list[WorkspaceOut])
def list_workspaces(request, slug: str):
    member = current_member(request, slug)
    return list(workspaces_for(member))


@router.post("/{slug}/workspaces", response={201: WorkspaceOut})
def create_workspace(request, slug: str, payload: WorkspaceIn):
    member = current_member(request, slug)
    workspace = workspaces.create(
        actor=member, name=payload.name, key=payload.key, description=payload.description
    )
    return Status(201, workspace)


@router.get("/{slug}/workspaces/{key}", response=WorkspaceOut)
def read_workspace(request, slug: str, key: str):
    workspace, _ = current_workspace(request, slug, key)
    return workspace


@router.patch("/{slug}/workspaces/{key}", response=WorkspaceOut)
def patch_workspace(request, slug: str, key: str, payload: WorkspacePatch):
    workspace, member = current_workspace(request, slug, key)
    workspace = workspaces.update(
        actor=member,
        workspace=workspace,
        name=payload.name,
        description=payload.description,
    )
    publish(workspace=workspace, scope=WORKFLOW, actor=member)
    return workspace


@router.delete("/{slug}/workspaces/{key}", response={204: None})
def archive_workspace(request, slug: str, key: str):
    workspace, member = current_workspace(request, slug, key)
    workspaces.archive(actor=member, workspace=workspace)
    return Status(204, None)


@router.post("/{slug}/workspaces/{key}/restore", response=WorkspaceOut)
def restore_workspace(request, slug: str, key: str):
    member = current_member(request, slug)
    workspace = archived_workspace(member.org, key)
    return workspaces.restore(actor=member, workspace=workspace)


@router.get("/{slug}/workspaces/{key}/members", response=list[WorkspaceMemberOut])
def list_workspace_members(request, slug: str, key: str):
    """Who is in this workspace, and what to type to name them in a comment.

    The org wide list is the wrong one here. It would offer a restricted person
    as an assignee for work they cannot open, and the save would be refused.
    """
    workspace, _ = current_workspace(request, slug, key)
    people = list(members_who_see(workspace))
    handles = unique_handles(people)

    return [{"member": person, "handle": handles.get(person.pk)} for person in people]


@router.get("/{slug}/workspaces/{key}/workflow", response=WorkflowOut)
def read_workflow(request, slug: str, key: str):
    workspace, _ = current_workspace(request, slug, key)
    return {
        "states": list(states_of(workspace)),
        "transitions": list(transitions_of(workspace)),
    }


@router.post("/{slug}/workspaces/{key}/states", response={201: StateOut})
def add_state(request, slug: str, key: str, payload: StateIn):
    workspace, member = current_workspace(request, slug, key)
    state = workspaces.add_state(
        actor=member,
        workspace=workspace,
        name=payload.name,
        kind=payload.kind,
        color=payload.color,
    )
    publish(workspace=workspace, scope=WORKFLOW, actor=member)
    return Status(201, state)


@router.patch("/{slug}/workspaces/{key}/states/{state_id}", response=StateOut)
def patch_state(request, slug: str, key: str, state_id: UUID, payload: StatePatch):
    workspace, member = current_workspace(request, slug, key)
    state = workspaces.update_state(
        actor=member,
        state=find_state(workspace, state_id),
        name=payload.name,
        kind=payload.kind,
        color=payload.color,
    )
    publish(workspace=workspace, scope=WORKFLOW, actor=member)
    return state


@router.post("/{slug}/workspaces/{key}/states/order", response={204: None})
def reorder_states(request, slug: str, key: str, payload: OrderIn):
    workspace, member = current_workspace(request, slug, key)
    workspaces.reorder_states(actor=member, workspace=workspace, ordered_ids=payload.state_ids)
    publish(workspace=workspace, scope=WORKFLOW, actor=member)
    return Status(204, None)


@router.delete("/{slug}/workspaces/{key}/states/{state_id}", response={204: None})
def remove_state(request, slug: str, key: str, state_id: UUID):
    workspace, member = current_workspace(request, slug, key)
    workspaces.remove_state(actor=member, state=find_state(workspace, state_id))
    publish(workspace=workspace, scope=WORKFLOW, actor=member)
    return Status(204, None)


@router.post("/{slug}/workspaces/{key}/transitions", response={201: TransitionOut})
def allow_move(request, slug: str, key: str, payload: MoveIn):
    workspace, member = current_workspace(request, slug, key)
    transition = workspaces.allow_move(
        actor=member,
        from_state=find_state(workspace, payload.from_state_id),
        to_state=find_state(workspace, payload.to_state_id),
    )
    publish(workspace=workspace, scope=WORKFLOW, actor=member)
    return Status(201, transition)


# A body on DELETE is awkward to send and awkward to read, so a transition is
# removed by its own id.
@router.delete("/{slug}/workspaces/{key}/transitions/{transition_id}", response={204: None})
def forbid_move(request, slug: str, key: str, transition_id: UUID):
    workspace, member = current_workspace(request, slug, key)
    transition = transition_by_id(workspace, transition_id)
    if transition is None:
        raise NotFound("No such transition.")

    workspaces.forbid_move(
        actor=member, from_state=transition.from_state, to_state=transition.to_state
    )
    publish(workspace=workspace, scope=WORKFLOW, actor=member)
    return Status(204, None)
