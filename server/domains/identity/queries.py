from uuid import UUID

from django.db.models import QuerySet

from domains.identity.models import InviteCode, OrgMember


def memberships_for(user) -> QuerySet[OrgMember]:
    # Ordered by organisation, because the model orders by the member's own
    # display name and every row here belongs to the same person.
    return (
        OrgMember.objects.active().filter(user=user).select_related("org").order_by("org__name")
    )


def membership_in(user, slug: str) -> OrgMember | None:
    return (
        OrgMember.objects.active()
        .filter(user=user, org__slug=slug)
        .select_related("org", "user")
        .first()
    )


def members_of(org) -> QuerySet[OrgMember]:
    return (
        OrgMember.objects.active()
        .filter(org=org)
        .select_related("user")
        .prefetch_related("workspace_grants__workspace")
    )


def member_by_id(org, member_id: UUID) -> OrgMember | None:
    return (
        OrgMember.objects.active()
        .filter(org=org, id=member_id)
        .select_related("user")
        .prefetch_related("workspace_grants__workspace")
        .first()
    )


def invites_for(org) -> QuerySet[InviteCode]:
    return InviteCode.objects.filter(org=org).select_related("created_by__user")


def invite_by_id(org, invite_id: UUID) -> InviteCode | None:
    return InviteCode.objects.filter(org=org, id=invite_id).first()
