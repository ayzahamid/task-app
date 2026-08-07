from uuid import UUID

from django.db.models import QuerySet

from domains.comments.models import Comment


def comments_on(task) -> QuerySet[Comment]:
    return (
        Comment.objects.filter(task=task, deleted_at__isnull=True)
        .select_related("author__user")
        .prefetch_related("mentions__user")
    )


def comment_by_id(task, comment_id: UUID) -> Comment | None:
    return (
        Comment.objects.filter(task=task, deleted_at__isnull=True, id=comment_id)
        .select_related("author__user")
        .first()
    )
