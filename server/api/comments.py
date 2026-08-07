from datetime import datetime
from uuid import UUID

from ninja import Router, Schema, Status

from api.access import current_workspace
from api.schemas import MemberOut
from api.tasks import find_task
from domains.comments import operations as comments
from domains.comments.queries import comment_by_id, comments_on
from realtime.events import COMMENTS, publish
from shared.errors import NotFound

router = Router()


class CommentOut(Schema):
    id: UUID
    body: str
    author: MemberOut | None
    mentions: list[MemberOut]
    created_at: datetime
    edited_at: datetime | None


class CommentIn(Schema):
    body: str


BASE = "/{slug}/workspaces/{key}/tasks/{task_key}/comments"


# TODO: unbounded, like the task list. A busy task will want the newest page
# and a way back through the rest.
@router.get(BASE, response=list[CommentOut])
def list_comments(request, slug: str, key: str, task_key: str):
    workspace, _ = current_workspace(request, slug, key)
    return list(comments_on(find_task(workspace, task_key)))


@router.post(BASE, response={201: CommentOut})
def post_comment(request, slug: str, key: str, task_key: str, payload: CommentIn):
    workspace, member = current_workspace(request, slug, key)
    task = find_task(workspace, task_key)
    comment = comments.post(actor=member, task=task, body=payload.body)
    publish(workspace=workspace, scope=COMMENTS, actor=member, task_key=task.key)
    return Status(201, comment)


@router.patch(BASE + "/{comment_id}", response=CommentOut)
def edit_comment(
    request, slug: str, key: str, task_key: str, comment_id: UUID, payload: CommentIn
):
    workspace, member = current_workspace(request, slug, key)
    task = find_task(workspace, task_key)
    comment = comment_by_id(task, comment_id)
    if comment is None:
        raise NotFound("No such comment.")

    comment = comments.edit(actor=member, comment=comment, body=payload.body)
    publish(workspace=workspace, scope=COMMENTS, actor=member, task_key=task.key)
    return comment


@router.delete(BASE + "/{comment_id}", response={204: None})
def delete_comment(request, slug: str, key: str, task_key: str, comment_id: UUID):
    workspace, member = current_workspace(request, slug, key)
    task = find_task(workspace, task_key)
    comment = comment_by_id(task, comment_id)
    if comment is None:
        raise NotFound("No such comment.")

    comments.remove(actor=member, comment=comment)
    publish(workspace=workspace, scope=COMMENTS, actor=member, task_key=task.key)
    return Status(204, None)
