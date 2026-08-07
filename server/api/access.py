from domains.identity.models import OrgMember
from domains.identity.queries import membership_in
from shared.errors import NotAllowed, NotFound


def current_member(request, slug: str) -> OrgMember:
    """The caller's membership of one organisation.

    Somebody who is not a member gets 404 rather than 403, so the API never
    confirms that an organisation exists to people outside it.
    """
    member = membership_in(request.user, slug)
    if member is None:
        raise NotFound("No such organisation.")
    return member


def require_role(request, slug: str, role: str) -> OrgMember:
    member = current_member(request, slug)
    if not member.at_least(role):
        raise NotAllowed("You do not have permission to do that here.")
    return member
