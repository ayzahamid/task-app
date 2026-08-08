from django.db import models
from django.db.models import F, Q

from domains.identity.models import OrgMember
from domains.workspaces.models import CLOSED_KINDS, StateKind, WorkflowState, Workspace
from shared.models import Record

MAX_DEPTH = 4

# Zero padded so paths sort and compare as plain text.
SEGMENT_WIDTH = 6

PRIORITIES = [
    (0, "P0 Now"),
    (1, "P1 High"),
    (2, "P2 Normal"),
    (3, "P3 Low"),
    (4, "P4 Someday"),
]


def segment(number: int) -> str:
    return f"{number:0{SEGMENT_WIDTH}d}"


def ancestor_paths(path: str) -> list[str]:
    """Every path above this one, nearest last.

    "000001.000007.000002" gives ["000001", "000001.000007"]. Rollups walk this
    rather than following parent links one query at a time.
    """
    parts = path.split(".")
    return [".".join(parts[:depth]) for depth in range(1, len(parts))]


class TaskQuerySet(models.QuerySet["Task"]):
    def alive(self):
        return self.filter(deleted_at__isnull=True)

    def open(self):
        return self.exclude(state_kind__in=CLOSED_KINDS)

    def roots(self):
        return self.filter(parent__isnull=True)

    def subtree_of(self, task):
        """The task itself and everything under it, in one indexed prefix scan."""
        return self.filter(Q(pk=task.pk) | Q(path__startswith=f"{task.path}."))

    def with_related(self):
        """Everything a serialised task reaches, in one round trip.

        The grants are here because a restricted assignee is asked which
        workspaces they can see, and without this that is one more query per
        row in the list.
        """
        return self.select_related(
            "state", "parent", "assignee__user", "created_by__user"
        ).prefetch_related("assignee__workspace_grants__workspace")


class Task(Record):
    """A piece of work, which may contain other pieces of work.

    The tree is held as a materialised path rather than by walking parent links,
    so a whole branch is one prefix query and a rollup touches each ancestor
    once instead of once per level per child.
    """

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="tasks")
    # Sequential within the workspace. The key is this number with the
    # workspace prefix, and the path segment is this number padded.
    number = models.PositiveIntegerField()
    key = models.CharField(max_length=16)

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    parent = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="children"
    )
    path = models.CharField(max_length=64)
    depth = models.PositiveSmallIntegerField(default=0)

    # PROTECT because deleting a state that tasks sit in would leave them
    # nowhere. The workflow operations refuse it with a readable message first.
    state = models.ForeignKey(WorkflowState, on_delete=models.PROTECT, related_name="tasks")
    # Copied from state.kind so completion can be constrained and indexed
    # without a join. Kept in step by the operations layer and by a workflow backfill.
    state_kind = models.CharField(max_length=16, choices=StateKind.choices)
    completed_at = models.DateTimeField(null=True, blank=True)

    priority = models.PositiveSmallIntegerField(choices=PRIORITIES, default=2)
    start_date = models.DateField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)

    assignee = models.ForeignKey(
        OrgMember,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_tasks",
    )
    created_by = models.ForeignKey(
        OrgMember, on_delete=models.SET_NULL, null=True, related_name="created_tasks"
    )

    # Counts of everything below, so a parent can show progress without reading
    # its subtree and the invariant below can be a constraint.
    open_descendant_count = models.PositiveIntegerField(default=0)
    total_descendant_count = models.PositiveIntegerField(default=0)

    # Bumped on every write, so a client can tell that a row it is holding has
    # moved on. Nothing refuses a write on it yet.
    # TODO: compare it on PATCH and answer 409, once the drawer can send back
    # the version it rendered without fighting the live refresh.
    version = models.PositiveIntegerField(default=1)
    deleted_at = models.DateTimeField(null=True, blank=True)

    objects = TaskQuerySet.as_manager()

    class Meta:
        ordering = ["path"]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "key"], name="unique_task_key"),
            models.UniqueConstraint(fields=["workspace", "number"], name="unique_task_number"),
            models.UniqueConstraint(fields=["workspace", "path"], name="unique_task_path"),
            models.CheckConstraint(
                condition=Q(depth__lte=MAX_DEPTH), name="task_depth_within_limit"
            ),
            models.CheckConstraint(
                condition=Q(parent__isnull=True) | ~Q(parent=F("id")),
                name="task_is_not_its_own_parent",
            ),
            # Being finished and having a completion time are the same fact.
            models.CheckConstraint(
                condition=(
                    Q(completed_at__isnull=False, state_kind__in=CLOSED_KINDS)
                    | (Q(completed_at__isnull=True) & ~Q(state_kind__in=CLOSED_KINDS))
                ),
                name="task_completion_matches_state",
            ),
            # The one that matters. A parent cannot be done while anything
            # inside it is still open, and this is what makes that true of the
            # data rather than only of the code that usually writes it.
            models.CheckConstraint(
                condition=~Q(state_kind=StateKind.DONE, open_descendant_count__gt=0),
                name="task_not_done_over_open_children",
            ),
            models.CheckConstraint(
                condition=Q(due_date__isnull=True)
                | Q(start_date__isnull=True)
                | Q(due_date__gte=F("start_date")),
                name="task_due_date_is_not_before_start",
            ),
        ]
        indexes = [
            models.Index(fields=["workspace", "path"], name="idx_task_tree"),
            models.Index(fields=["workspace", "parent"], name="idx_task_children"),
            models.Index(fields=["workspace", "state"], name="idx_task_state"),
            models.Index(fields=["workspace", "assignee"], name="idx_task_assignee"),
            models.Index(
                fields=["workspace", "due_date"],
                name="idx_task_open_due",
                condition=Q(completed_at__isnull=True, deleted_at__isnull=True),
            ),
        ]

    def __str__(self) -> str:
        return f"{self.key} {self.title}"

    @property
    def is_complete(self) -> bool:
        return self.state_kind in CLOSED_KINDS

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    @property
    def done_descendant_count(self) -> int:
        return self.total_descendant_count - self.open_descendant_count

    @property
    def ancestor_paths(self) -> list[str]:
        return ancestor_paths(self.path)
