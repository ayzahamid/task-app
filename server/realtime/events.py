import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

log = logging.getLogger(__name__)

# Whoever has this workspace open. One group per workspace rather than one per
# task, because somebody looking at a list wants to know about all of it and
# somebody looking at one task is looking at the list behind it too.
GROUP = "workspace.{}"

TASKS = "tasks"
COMMENTS = "comments"
WORKFLOW = "workflow"
PEOPLE = "people"


def group_for(workspace_id) -> str:
    return GROUP.format(workspace_id)


def publish(*, workspace, scope: str, actor=None, task_key: str | None = None) -> None:
    """Tell the workspace that something changed.

    The message says what changed, never what it changed to. Everybody watching
    then asks the server for the current state through the same code that drew
    the page in the first place, so there is one description of a task instead
    of two that can drift apart.

    It also means the message is safe to fan out. Somebody whose access was
    taken away while their socket was open learns only that something happened,
    and the refresh that follows turns them away like any other request would.
    """
    message = {
        "type": "workspace.changed",
        "scope": scope,
        "task": task_key,
        "actor": str(actor.pk) if actor is not None else None,
    }

    try:
        layer = get_channel_layer()
        if layer is None:
            return
        async_to_sync(layer.group_send)(group_for(workspace.pk), message)
    except Exception:
        # A write that already succeeded must not fail because the broadcast
        # did. The cost of a dropped message is that other people see the
        # change on their next navigation rather than immediately.
        log.warning("Could not announce a change in %s", workspace.key, exc_info=True)
