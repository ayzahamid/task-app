import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


def task_url(task) -> str:
    """A link that opens the task itself, not the list it happens to be in."""
    workspace = task.workspace
    return f"{settings.APP_BASE_URL}/{workspace.org.slug}/{workspace.key}?task={task.key}"


def send(*, subject: str, template: str, to: str, context: dict) -> None:
    message = EmailMultiAlternatives(
        subject=subject,
        body=render_to_string(f"{template}.txt", context),
        to=[to],
    )
    message.attach_alternative(render_to_string(f"{template}.html", context), "text/html")

    try:
        message.send()
    except OSError:
        # The thing being described has already happened and been saved. Not
        # being able to say so is worth knowing about, not worth undoing it.
        logger.exception("notification failed template=%s to=%s", template, to)


# TODO: one email per mention, sent from the request thread. A person named in
# five comments at once gets five. Wants batching behind a queue.
def send_mention(*, comment, member) -> None:
    """Tell somebody a comment named them, once the comment has committed."""
    task = comment.task
    context = {
        "name": member.user.display_name,
        "author": comment.author.user.display_name if comment.author else "Somebody",
        "task_key": task.key,
        "task_title": task.title,
        "body": comment.body,
        "task_url": task_url(task),
    }

    transaction.on_commit(
        lambda: send(
            subject=f"{context['author']} mentioned you on {task.key}",
            template="comments/mention",
            to=member.user.email,
            context=context,
        )
    )
