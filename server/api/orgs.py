from datetime import datetime
from uuid import UUID

from ninja import Router, Schema, Status

from api.deps import current_member, require_role
from api.schemas import MemberOut
from domains.identity import ops
from domains.identity.models import InviteCode, OrgMember, OrgRole
from domains.identity.queries import invites_for, members_of
from kernel.errors import NotFound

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
    target = OrgMember.objects.active().filter(org=actor.org, id=member_id).first()
    if target is None:
        raise NotFound("No such member.")
    return ops.change_role(actor=actor, member=target, role=payload.role)


@router.delete("/{slug}/members/{member_id}", response={204: None})
def remove_member(request, slug: str, member_id: UUID):
    actor = current_member(request, slug)
    target = OrgMember.objects.active().filter(org=actor.org, id=member_id).first()
    if target is None:
        raise NotFound("No such member.")
    ops.deactivate_member(actor=actor, member=target)
    return Status(204, None)


@router.get("/{slug}/invites", response=list[InviteOut])
def list_invites(request, slug: str):
    member = require_role(request, slug, OrgRole.ADMIN)
    return list(invites_for(member.org))


@router.post("/{slug}/invites", response={201: InviteOut})
def create_invite(request, slug: str, payload: InviteIn):
    member = current_member(request, slug)
    invite = ops.issue_invite(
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
    invite = InviteCode.objects.filter(org=member.org, id=invite_id).first()
    if invite is None:
        raise NotFound("No such invite.")
    return ops.revoke_invite(actor=member, invite=invite)
