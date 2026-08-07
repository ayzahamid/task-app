from django.db import transaction
from django.utils import timezone

from domains.comments.emails import send_mention
from domains.comments.mentions import find_mentions
from domains.comments.models import Comment, Mention
from domains.identity.models import OrgMember, OrgRole
from domains.tasks.models import Task
from domains.workspaces.queries import members_who_see
from shared.errors import Invalid, NotAllowed

MAX_LENGTH = 4000


def check_body(body: str) -> str:
    body = body.strip()
    if not body:
        raise Invalid("Write something first.", field="body")
    if len(body) > MAX_LENGTH:
        raise Invalid(f"A comment can be up to {MAX_LENGTH} characters.", field="body")
    return body


@transaction.atomic
def resolve_mentions(comment: Comment) -> list[OrgMember]:
    """Recompute who the comment names, and return the ones newly named.

    Run on every write, so editing a comment to remove somebody drops them and
    editing it to add somebody picks them up. Only the new ones come back,
    which is what stops an edit notifying the same person twice.
    """
    # Only people who can open this workspace. Naming somebody outside it
    # would send them to a page that turns them away.
    can_see = members_who_see(comment.task.workspace)
    named = find_mentions(comment.body, can_see)
    wanted = {member.pk for member in named}

    existing = Mention.objects.filter(comment=comment)
    existing.exclude(member_id__in=wanted).delete()
    already = set(existing.values_list("member_id", flat=True))

    fresh = [member for member in named if member.pk not in already]
    Mention.objects.bulk_create(Mention(comment=comment, member=member) for member in fresh)

    return fresh


def announce(comment: Comment, named: list[OrgMember]) -> None:
    """Tell the people a comment named, except whoever wrote it."""
    for member in named:
        if comment.author_id and member.pk == comment.author_id:
            continue

        send_mention(comment=comment, member=member)
        Mention.objects.filter(comment=comment, member=member).update(
            notified_at=timezone.now()
        )


@transaction.atomic
def post(*, actor: OrgMember, task: Task, body: str) -> Comment:
    comment = Comment.objects.create(task=task, author=actor, body=check_body(body))
    announce(comment, resolve_mentions(comment))
    return comment


@transaction.atomic
def edit(*, actor: OrgMember, comment: Comment, body: str) -> Comment:
    if comment.author_id != actor.pk:
        raise NotAllowed("You can only edit your own comments.")

    body = check_body(body)
    if body != comment.body:
        comment.body = body
        comment.edited_at = timezone.now()
        comment.save(update_fields=["body", "edited_at", "updated_at"])
        announce(comment, resolve_mentions(comment))

    return comment


@transaction.atomic
def remove(*, actor: OrgMember, comment: Comment) -> Comment:
    """Delete a comment.

    Its author can, and so can an admin, because somebody has to be able to
    take down what should not have been said.
    """
    if comment.author_id != actor.pk and not actor.at_least(OrgRole.ADMIN):
        raise NotAllowed("You can only delete your own comments.")

    comment.deleted_at = timezone.now()
    comment.save(update_fields=["deleted_at", "updated_at"])
    return comment
