from django.db.models import QuerySet

from domains.identity.models import InviteCode, OrgMember


def memberships_for(user) -> QuerySet[OrgMember]:
    return OrgMember.objects.active().filter(user=user).select_related("org")


def membership_in(user, slug: str) -> OrgMember | None:
    return (
        OrgMember.objects.active()
        .filter(user=user, org__slug=slug)
        .select_related("org", "user")
        .first()
    )


def members_of(org) -> QuerySet[OrgMember]:
    return OrgMember.objects.active().filter(org=org).select_related("user")


def invites_for(org) -> QuerySet[InviteCode]:
    return InviteCode.objects.filter(org=org).select_related("created_by__user")
