from datetime import datetime
from uuid import UUID

from ninja import Router, Schema, Status

from api.access import current_member, require_role
from api.schemas import MemberOut, OrgOut
from domains.identity import operations as identity
from domains.identity.models import OrgRole
from domains.identity.queries import invite_by_id, invites_for, member_by_id, members_of
from domains.workspaces.models import Workspace
from domains.workspaces.queries import granted_workspace_ids
from shared.errors import NotFound

router = Router()


class InviteOut(Schema):
    id: UUID
    code: str
    email: str
    role: str
    restricted: bool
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
    restricted: bool = False
    workspace_keys: list[str] = []


class AccessIn(Schema):
    restricted: bool
    workspace_keys: list[str] = []


class RoleIn(Schema):
    role: str


class OrgPatch(Schema):
    name: str


@router.get("/{slug}", response=OrgOut)
def read_org(request, slug: str):
    return current_member(request, slug).org


@router.patch("/{slug}", response=OrgOut)
def patch_org(request, slug: str, payload: OrgPatch):
    member = current_member(request, slug)
    return identity.rename_organization(actor=member, name=payload.name)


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
        restricted=payload.restricted,
        workspaces=named_workspaces(member.org, payload.workspace_keys),
    )
    return Status(201, invite)


@router.post("/{slug}/invites/{invite_id}/revoke", response=InviteOut)
def revoke_invite(request, slug: str, invite_id: UUID):
    member = current_member(request, slug)
    invite = invite_by_id(member.org, invite_id)
    if invite is None:
        raise NotFound("No such invite.")
    return identity.revoke_invite(actor=member, invite=invite)


def named_workspaces(org, keys: list[str]) -> list[Workspace]:
    if not keys:
        return []

    found = list(Workspace.objects.live().filter(org=org, key__in=[k.upper() for k in keys]))
    if len(found) != len(set(k.upper() for k in keys)):
        raise NotFound("One of those workspaces does not exist.")
    return found


@router.get("/{slug}/members/{member_id}/access", response=dict)
def read_access(request, slug: str, member_id: UUID):
    actor = current_member(request, slug)
    target = member_by_id(actor.org, member_id)
    if target is None:
        raise NotFound("No such member.")

    granted = granted_workspace_ids(target)
    return {
        "restricted": target.restricted,
        "workspace_keys": list(
            Workspace.objects.filter(id__in=granted).values_list("key", flat=True)
        ),
    }


@router.put("/{slug}/members/{member_id}/access", response=MemberOut)
def set_access(request, slug: str, member_id: UUID, payload: AccessIn):
    actor = current_member(request, slug)
    target = member_by_id(actor.org, member_id)
    if target is None:
        raise NotFound("No such member.")

    return identity.set_workspace_access(
        actor=actor,
        member=target,
        restricted=payload.restricted,
        workspaces=named_workspaces(actor.org, payload.workspace_keys),
    )
