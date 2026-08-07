from domains.identity.models import OrgMember
from domains.identity.queries import membership_in
from domains.workspaces.models import Workspace
from domains.workspaces.queries import visible_workspace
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


def current_workspace(request, slug: str, key: str) -> tuple[Workspace, OrgMember]:
    """The workspace in the URL, and the caller's standing in its organisation.

    A restricted member asking for a workspace they were not given gets 404,
    the same answer as one that does not exist, so the list of what else the
    organisation has stays private.
    """
    member = current_member(request, slug)
    workspace = visible_workspace(member, key)
    if workspace is None:
        raise NotFound("No such workspace.")
    return workspace, member
