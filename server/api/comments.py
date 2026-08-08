from datetime import datetime
from uuid import UUID

from ninja import Router, Schema, Status

from api.access import current_workspace
from api.schemas import MemberOut, PageInfo
from api.tasks import find_task
from domains.comments import operations as comments
from domains.comments.queries import comment_by_id, comments_on
from realtime.events import COMMENTS, publish
from shared import paging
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


class CommentPage(Schema):
    items: list[CommentOut]
    page: PageInfo


BASE = "/{slug}/workspaces/{key}/tasks/{task_key}/comments"


@router.get(BASE, response=CommentPage)
def list_comments(
    request,
    slug: str,
    key: str,
    task_key: str,
    limit: int | None = None,
    offset: int | None = None,
):
    """The newest comments, and how many older ones are behind them.

    A conversation is read from the bottom, so a page is taken from the end and
    then turned back the right way up. Offset walks backwards through the older
    ones from there.
    """
    workspace, _ = current_workspace(request, slug, key)
    at = paging.window(limit, offset)

    found = comments_on(find_task(workspace, task_key))
    newest = paging.page(found.order_by("-created_at", "-id"), at)

    return {
        "items": list(reversed(newest.items)),
        "page": {
            "total": newest.total,
            "limit": newest.limit,
            "offset": newest.offset,
            "has_more": newest.has_more,
        },
    }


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
