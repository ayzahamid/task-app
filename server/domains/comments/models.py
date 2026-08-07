from django.db import models

from domains.identity.models import OrgMember
from domains.tasks.models import Task
from shared.models import Record


class Comment(Record):
    """Something somebody said about a task.

    Flat rather than threaded. A reply to a reply is rarely what people want on
    a task, and a thread that can nest is a tree to render, a depth to cap and
    an order to argue about, for very little.
    """

    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        OrgMember, on_delete=models.SET_NULL, null=True, related_name="comments"
    )
    body = models.TextField()

    # Worked out from the body when it is saved, so the text and the list can
    # never disagree. Editing a comment recalculates it.
    mentions = models.ManyToManyField(
        OrgMember, related_name="mentioned_in", blank=True, through="Mention"
    )

    edited_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["task", "created_at"], name="idx_comment_task_time")]

    def __str__(self) -> str:
        return f"Comment on {self.task_id}"

    @property
    def is_edited(self) -> bool:
        return self.edited_at is not None

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None


class Mention(Record):
    """Joins a comment to somebody it names.

    A table of its own rather than a plain many to many, so a notification can
    record that it was sent without a second place to look.
    """

    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, related_name="mention_rows")
    member = models.ForeignKey(OrgMember, on_delete=models.CASCADE, related_name="mention_rows")
    notified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["comment", "member"], name="one_mention_per_person_per_comment"
            )
        ]

    def __str__(self) -> str:
        return f"{self.member_id} named in {self.comment_id}"
