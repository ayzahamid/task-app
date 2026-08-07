from uuid import UUID

from ninja import Schema


class UserOut(Schema):
    id: UUID
    email: str
    display_name: str
    avatar_color: str
    initials: str


class OrgOut(Schema):
    id: UUID
    name: str
    slug: str


class MembershipOut(Schema):
    id: UUID
    role: str
    org: OrgOut


class MemberOut(Schema):
    id: UUID
    role: str
    restricted: bool
    user: UserOut
    workspace_keys: list[str]

    @staticmethod
    def resolve_workspace_keys(member) -> list[str]:
        """Empty for anybody who sees everything, which is most people."""
        if member.sees_every_workspace:
            return []
        return [grant.workspace.key for grant in member.workspace_grants.all()]


class SessionOut(Schema):
    user: UserOut
    memberships: list[MembershipOut]
