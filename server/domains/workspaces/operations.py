import re

from django.db import connection, transaction
from django.utils import timezone

from domains.identity.models import OrgMember, OrgRole
from domains.workspaces.models import (
    DEFAULT_STATES,
    DEFAULT_TRANSITIONS,
    StateKind,
    WorkflowState,
    WorkflowTransition,
    Workspace,
)
from domains.workspaces.queries import can_move, states_of
from shared.errors import Conflict, Invalid, NotAllowed

KEY_PATTERN = re.compile(r"^[A-Z][A-Z0-9]{1,4}$")


def require_admin(actor: OrgMember, what: str) -> None:
    if not actor.at_least(OrgRole.ADMIN):
        raise NotAllowed(f"Only an admin can {what}.")


def derive_key(name: str) -> str:
    """Build a key from the name, so nobody has to invent one.

    Initials when there are several words, otherwise the opening letters of the
    only one. ENG rather than ENGI, because that is what people write.
    """
    words = re.findall(r"[A-Za-z0-9]+", name)
    if len(words) >= 2:
        candidate = "".join(word[0] for word in words)[:4]
    else:
        candidate = (words[0] if words else "")[:3]

    candidate = candidate.upper()
    return candidate if KEY_PATTERN.match(candidate) else "WS"


def free_key(org, wanted: str) -> str:
    """Nudge a derived key until it is free.

    Only used when nobody asked for a particular key. Two workspaces called
    Engineering should both be creatable without the second person having to
    understand why the obvious name was refused.
    """
    taken = set(Workspace.objects.filter(org=org).values_list("key", flat=True))
    if wanted not in taken:
        return wanted

    stem = wanted[:4]
    for suffix in range(2, 10):
        candidate = f"{stem}{suffix}"
        if candidate not in taken:
            return candidate

    raise Conflict("Could not find a free key. Choose one yourself.", field="key")


@transaction.atomic
def create(*, actor: OrgMember, name: str, key: str = "", description: str = "") -> Workspace:
    """Make a workspace and give it a workflow to start from.

    A workspace with no states could not hold a task, so seeding is part of
    creating rather than a later step somebody has to remember.
    """
    require_admin(actor, "create a workspace")

    name = name.strip()
    if not name:
        raise Invalid("Give the workspace a name.", field="name")

    # A key somebody typed is theirs to get right, so a clash is an error they
    # can act on. A key we invented is ours to make work.
    asked_for = key.strip().upper()
    if asked_for:
        if not KEY_PATTERN.match(asked_for):
            raise Invalid(
                "A key is two to five characters, starting with a letter.", field="key"
            )
        clash = Workspace.objects.filter(org=actor.org, key=asked_for).first()
        if clash is not None:
            # An archived workspace still holds its key, so say so rather than
            # leaving somebody hunting for a workspace they cannot see.
            raise Conflict(
                f"The archived workspace {clash.name} still uses that key. Restore it instead."
                if clash.is_archived
                else "Another workspace already uses that key.",
                field="key",
            )
        key = asked_for
    else:
        key = free_key(actor.org, derive_key(name))

    workspace = Workspace.objects.create(
        org=actor.org,
        name=name,
        key=key,
        description=description.strip(),
        created_by=actor,
    )
    seed_workflow(workspace)
    return workspace


@transaction.atomic
def seed_workflow(workspace: Workspace) -> None:
    states = {
        name: WorkflowState.objects.create(
            workspace=workspace,
            name=name,
            kind=kind,
            color=color,
            position=position * 10,
            is_initial=is_initial,
        )
        for position, (name, kind, color, is_initial) in enumerate(DEFAULT_STATES)
    }

    WorkflowTransition.objects.bulk_create(
        WorkflowTransition(
            workspace=workspace, from_state=states[source], to_state=states[target]
        )
        for source, target in DEFAULT_TRANSITIONS
    )


@transaction.atomic
def update(
    *,
    actor: OrgMember,
    workspace: Workspace,
    name: str | None = None,
    description: str | None = None,
) -> Workspace:
    require_admin(actor, "change a workspace")

    changed: list[str] = []

    if name is not None:
        name = name.strip()
        if not name:
            raise Invalid("Give the workspace a name.", field="name")
        workspace.name = name
        changed.append("name")

    if description is not None:
        workspace.description = description.strip()
        changed.append("description")

    if changed:
        workspace.save(update_fields=[*changed, "updated_at"])
    return workspace


@transaction.atomic
def archive(*, actor: OrgMember, workspace: Workspace) -> Workspace:
    require_admin(actor, "archive a workspace")

    if workspace.archived_at is None:
        workspace.archived_at = timezone.now()
        workspace.save(update_fields=["archived_at", "updated_at"])
    return workspace


@transaction.atomic
def restore(*, actor: OrgMember, workspace: Workspace) -> Workspace:
    """Bring an archived workspace back.

    Archiving hides a workspace rather than destroying it, so there has to be a
    way back or the hiding is just a slow delete.
    """
    require_admin(actor, "restore a workspace")

    # No key check is needed. An archived workspace keeps its key, because the
    # unique constraint does not exclude archived rows, so nothing can have
    # taken it. That is deliberate: ENG-142 has to keep meaning one task
    # forever, which it would not if ENG could be handed to a new workspace.
    if workspace.archived_at is not None:
        workspace.archived_at = None
        workspace.save(update_fields=["archived_at", "updated_at"])
    return workspace


def next_task_number(workspace: Workspace) -> int:
    """Take the next number for this workspace.

    One statement, so two tasks created at the same moment cannot be handed the
    same number and nothing has to hold a lock while it thinks. The number is
    returned raw because the key and the tree path are both built from it.
    """
    table = Workspace._meta.db_table
    with connection.cursor() as cursor:
        cursor.execute(
            f"UPDATE {table} SET task_counter = task_counter + 1 "
            "WHERE id = %s RETURNING task_counter",
            [str(workspace.pk)],
        )
        return cursor.fetchone()[0]


def task_key(workspace: Workspace, number: int) -> str:
    return f"{workspace.key}-{number}"


@transaction.atomic
def add_state(
    *, actor: OrgMember, workspace: Workspace, name: str, kind: str, color: str = "#8b98a9"
) -> WorkflowState:
    require_admin(actor, "change the workflow")

    name = name.strip()
    if not name:
        raise Invalid("Give the state a name.", field="name")
    if kind not in StateKind.values:
        raise Invalid("That is not a kind of state.", field="kind")
    if WorkflowState.objects.filter(workspace=workspace, name__iexact=name).exists():
        raise Conflict("This workspace already has a state with that name.", field="name")

    last = states_of(workspace).order_by("-position").first()
    return WorkflowState.objects.create(
        workspace=workspace,
        name=name,
        kind=kind,
        color=color,
        position=(last.position + 10) if last else 0,
    )


@transaction.atomic
def update_state(
    *,
    actor: OrgMember,
    state: WorkflowState,
    name: str | None = None,
    kind: str | None = None,
    color: str | None = None,
) -> WorkflowState:
    require_admin(actor, "change the workflow")

    changed: list[str] = []

    if name is not None:
        name = name.strip()
        if not name:
            raise Invalid("Give the state a name.", field="name")
        clash = (
            WorkflowState.objects.filter(workspace_id=state.workspace_id, name__iexact=name)
            .exclude(pk=state.pk)
            .exists()
        )
        if clash:
            raise Conflict("This workspace already has a state with that name.", field="name")
        state.name = name
        changed.append("name")

    if kind is not None:
        if kind not in StateKind.values:
            raise Invalid("That is not a kind of state.", field="kind")
        state.kind = kind
        changed.append("kind")

    if color is not None:
        state.color = color
        changed.append("color")

    if changed:
        state.save(update_fields=[*changed, "updated_at"])
    return state


@transaction.atomic
def reorder_states(*, actor: OrgMember, workspace: Workspace, ordered_ids: list) -> None:
    """Put the states in the given order.

    Everything named has to be here and nothing may be missing, so a stale list
    from a client that has not seen a new state cannot silently drop it.
    """
    require_admin(actor, "change the workflow")

    states = {str(state.id): state for state in states_of(workspace)}
    given = [str(state_id) for state_id in ordered_ids]

    if sorted(given) != sorted(states) or len(given) != len(set(given)):
        raise Invalid("The order has to list every state in this workspace exactly once.")

    for position, state_id in enumerate(given):
        states[state_id].position = position * 10

    WorkflowState.objects.bulk_update(states.values(), ["position"])


@transaction.atomic
def remove_state(*, actor: OrgMember, state: WorkflowState) -> None:
    """Delete a state, provided nothing depends on it.

    The foreign key from task to state is PROTECT, so the database would refuse
    this anyway. Counting first turns that into a sentence that says how many
    tasks are in the way.
    """
    require_admin(actor, "change the workflow")

    if state.is_initial:
        raise Conflict("The state new tasks start in cannot be deleted.")
    if states_of(state.workspace).count() <= 2:
        raise Conflict("A workflow needs at least two states.")

    # Imported here because work depends on workspaces, and importing it at
    # module level would make that circular.
    from domains.tasks.queries import tasks_in_state

    sitting_here = tasks_in_state(state).count()
    if sitting_here:
        raise Conflict(
            f"{sitting_here} {'task is' if sitting_here == 1 else 'tasks are'} in "
            f"{state.name}. Move them somewhere else first."
        )

    state.delete()


@transaction.atomic
def allow_move(*, actor: OrgMember, from_state: WorkflowState, to_state: WorkflowState):
    require_admin(actor, "change the workflow")

    if from_state.workspace_id != to_state.workspace_id:
        raise Invalid("Those states belong to different workspaces.")
    if from_state.pk == to_state.pk:
        raise Invalid("A move has to go somewhere else.")

    transition, _ = WorkflowTransition.objects.get_or_create(
        workspace_id=from_state.workspace_id, from_state=from_state, to_state=to_state
    )
    return transition


@transaction.atomic
def forbid_move(
    *, actor: OrgMember, from_state: WorkflowState, to_state: WorkflowState
) -> None:
    require_admin(actor, "change the workflow")

    WorkflowTransition.objects.filter(from_state=from_state, to_state=to_state).delete()


def check_move(from_state: WorkflowState, to_state: WorkflowState) -> None:
    """Raise unless the workflow allows this move.

    The task slice calls this before writing, so an illegal move is a 409 with
    a readable reason rather than a silently accepted write.
    """
    if not can_move(from_state, to_state):
        raise Conflict(
            f"This workflow does not allow {from_state.name} to become {to_state.name}.",
            field="state",
        )
