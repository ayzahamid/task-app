from django.db import transaction

from domains.comments.emails import send, task_url


def send_assignment(*, task, assignee, actor) -> None:
    """Tell somebody a task is now theirs.

    Queued on commit, so nobody is told about a change that later rolls back.
    Assigning something to yourself sends nothing; you already know.
    """
    if actor is not None and assignee.pk == actor.pk:
        return

    context = {
        "name": assignee.user.display_name,
        "actor": actor.user.display_name if actor else "Somebody",
        "task_key": task.key,
        "task_title": task.title,
        "workspace": task.workspace.name,
        "task_url": task_url(task),
    }

    transaction.on_commit(
        lambda: send(
            subject=f"{context['actor']} assigned you {task.key}",
            template="tasks/assignment",
            to=assignee.user.email,
            context=context,
        )
    )
