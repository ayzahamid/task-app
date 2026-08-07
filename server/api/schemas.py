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
    user: UserOut


class SessionOut(Schema):
    user: UserOut
    memberships: list[MembershipOut]
