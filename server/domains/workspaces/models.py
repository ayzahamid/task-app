from django.db import models
from django.db.models import Q

from domains.identity.models import Organization, OrgMember
from shared.models import Record


class StateKind(models.TextChoices):
    """What a state means to the application.

    Names are the team's to change; kind is what the code reasons about. Asking
    "is this finished?" must not depend on somebody not renaming a column.
    """

    BACKLOG = "backlog", "Not started"
    ACTIVE = "active", "In progress"
    BLOCKED = "blocked", "Blocked"
    DONE = "done", "Done"
    CANCELLED = "cancelled", "Cancelled"


# The kinds that mean a task is off the board and counts as closed.
CLOSED_KINDS = (StateKind.DONE, StateKind.CANCELLED)

# Seeded into every new workspace. Position, colour and name are all editable
# afterwards; the kinds are what the defaults really pin down.
DEFAULT_STATES = [
    ("Backlog", StateKind.BACKLOG, "#8b98a9", True),
    ("In progress", StateKind.ACTIVE, "#2f6df5", False),
    ("Blocked", StateKind.BLOCKED, "#b0700c", False),
    ("Done", StateKind.DONE, "#12925a", False),
    ("Cancelled", StateKind.CANCELLED, "#98a3b3", False),
]

# Which moves a new workspace allows, by state name. Backlog to Done is absent
# on purpose: nothing is finished without having been started.
DEFAULT_TRANSITIONS = [
    ("Backlog", "In progress"),
    ("Backlog", "Cancelled"),
    ("In progress", "Blocked"),
    ("In progress", "Done"),
    ("In progress", "Backlog"),
    ("In progress", "Cancelled"),
    ("Blocked", "In progress"),
    ("Blocked", "Cancelled"),
    ("Done", "In progress"),
    ("Cancelled", "Backlog"),
]


class WorkspaceQuerySet(models.QuerySet["Workspace"]):
    def live(self):
        return self.filter(archived_at__isnull=True)


class Workspace(Record):
    """A division inside an organisation, and the thing tasks belong to.

    It owns its own workflow, so Engineering and Content can disagree about
    what the stages are without either of them being wrong.
    """

    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="workspaces")
    name = models.CharField(max_length=80)
    # Two to five letters, uppercased. Task keys read ENG-142 rather than a
    # uuid, so this ends up in every URL and every conversation.
    key = models.CharField(max_length=5)
    description = models.CharField(max_length=200, blank=True)
    # Handed out by an atomic increment, so two tasks can never take the same
    # number. Gaps are fine; reuse is not.
    task_counter = models.PositiveIntegerField(default=0)
    archived_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        OrgMember, on_delete=models.SET_NULL, null=True, related_name="created_workspaces"
    )

    objects = WorkspaceQuerySet.as_manager()

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["org", "key"], name="unique_workspace_key_per_org"),
            models.CheckConstraint(
                condition=Q(key__regex=r"^[A-Z][A-Z0-9]{1,4}$"),
                name="workspace_key_is_short_and_uppercase",
            ),
        ]
        indexes = [models.Index(fields=["org", "archived_at"], name="idx_workspace_org_live")]

    def __str__(self) -> str:
        return f"{self.key} {self.name}"

    @property
    def is_archived(self) -> bool:
        return self.archived_at is not None


class WorkflowState(Record):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="states")
    name = models.CharField(max_length=40)
    kind = models.CharField(max_length=16, choices=StateKind.choices)
    color = models.CharField(max_length=7, default="#8b98a9")
    position = models.PositiveIntegerField(default=0)
    # Where a new task lands. Exactly one per workspace.
    is_initial = models.BooleanField(default=False)

    class Meta:
        ordering = ["position", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["workspace", "name"], name="unique_state_name_per_workspace"
            ),
            models.UniqueConstraint(
                fields=["workspace"],
                condition=Q(is_initial=True),
                name="one_initial_state_per_workspace",
            ),
        ]
        indexes = [
            models.Index(fields=["workspace", "position"], name="idx_state_workspace_order")
        ]

    def __str__(self) -> str:
        return self.name

    @property
    def is_closed(self) -> bool:
        return self.kind in CLOSED_KINDS


class WorkflowTransition(Record):
    """One legal move, stored as a row.

    Which moves a workspace allows is data the team edits, not a rule compiled
    into the code. A move with no matching row is refused.
    """

    workspace = models.ForeignKey(
        Workspace, on_delete=models.CASCADE, related_name="transitions"
    )
    from_state = models.ForeignKey(
        WorkflowState, on_delete=models.CASCADE, related_name="moves_out"
    )
    to_state = models.ForeignKey(
        WorkflowState, on_delete=models.CASCADE, related_name="moves_in"
    )

    class Meta:
        ordering = ["from_state__position", "to_state__position"]
        constraints = [
            models.UniqueConstraint(
                fields=["from_state", "to_state"], name="unique_transition_pair"
            ),
            models.CheckConstraint(
                condition=~Q(from_state=models.F("to_state")),
                name="transition_goes_somewhere_else",
            ),
        ]
        indexes = [models.Index(fields=["workspace", "from_state"], name="idx_transition_from")]

    def __str__(self) -> str:
        return f"{self.from_state_id} to {self.to_state_id}"


class WorkspaceAccess(Record):
    """Which workspaces one person can see, when they cannot see all of them.

    An organisation member reaches every workspace by default, because that is
    what most teams want and a wall nobody asked for is just friction. Somebody
    marked as restricted reaches only the workspaces listed here, which is what
    makes it possible to bring in a contractor or a client without showing them
    everything.
    """

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="grants")
    member = models.ForeignKey(
        OrgMember, on_delete=models.CASCADE, related_name="workspace_grants"
    )

    class Meta:
        ordering = ["workspace__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["workspace", "member"], name="one_grant_per_workspace"
            )
        ]
        indexes = [models.Index(fields=["member"], name="idx_grant_member")]

    def __str__(self) -> str:
        return f"{self.member_id} can see {self.workspace_id}"
