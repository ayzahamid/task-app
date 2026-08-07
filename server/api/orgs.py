from datetime import datetime
from uuid import UUID

from ninja import Router, Schema, Status

from api.access import current_member, require_role
from api.schemas import MemberOut
from domains.identity import operations as identity
from domains.identity.models import OrgRole
from domains.identity.queries import invite_by_id, invites_for, member_by_id, members_of
from shared.errors import NotFound

router = Router()


class InviteOut(Schema):
    id: UUID
    code: str
    email: str
    role: str
    max_uses: int
    use_count: int
    expires_at: datetime
    revoked_at: datetime | None
    is_usable: bool


class InviteIn(Schema):
    role: str = OrgRole.MEMBER
    max_uses: int = 25
    expires_in_days: int = 7
    email: str = ""


class RoleIn(Schema):
    role: str


@router.get("/{slug}/members", response=list[MemberOut])
def list_members(request, slug: str):
    member = current_member(request, slug)
    return list(members_of(member.org))


@router.patch("/{slug}/members/{member_id}", response=MemberOut)
def set_role(request, slug: str, member_id: UUID, payload: RoleIn):
    actor = current_member(request, slug)
    target = member_by_id(actor.org, member_id)
    if target is None:
        raise NotFound("No such member.")
    return identity.change_role(actor=actor, member=target, role=payload.role)


@router.delete("/{slug}/members/{member_id}", response={204: None})
def remove_member(request, slug: str, member_id: UUID):
    actor = current_member(request, slug)
    target = member_by_id(actor.org, member_id)
    if target is None:
        raise NotFound("No such member.")
    identity.deactivate_member(actor=actor, member=target)
    return Status(204, None)


@router.get("/{slug}/invites", response=list[InviteOut])
def list_invites(request, slug: str):
    member = require_role(request, slug, OrgRole.ADMIN)
    return list(invites_for(member.org))


@router.post("/{slug}/invites", response={201: InviteOut})
def create_invite(request, slug: str, payload: InviteIn):
    member = current_member(request, slug)
    invite = identity.issue_invite(
        actor=member,
        role=payload.role,
        max_uses=payload.max_uses,
        expires_in_days=payload.expires_in_days,
        email=payload.email,
    )
    return Status(201, invite)


@router.post("/{slug}/invites/{invite_id}/revoke", response=InviteOut)
def revoke_invite(request, slug: str, invite_id: UUID):
    member = current_member(request, slug)
    invite = invite_by_id(member.org, invite_id)
    if invite is None:
        raise NotFound("No such invite.")
    return identity.revoke_invite(actor=member, invite=invite)
