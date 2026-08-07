from datetime import timedelta

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.text import slugify

from domains.identity.emails import send_invite, send_password_reset
from domains.identity.invite_codes import make_code, normalise_code
from domains.identity.models import (
    INVITABLE_ROLES,
    InviteCode,
    Organization,
    OrgMember,
    OrgRole,
    PasswordResetToken,
    User,
)
from domains.identity.tokens import hash_token, new_token
from shared.errors import Conflict, Invalid, NotAllowed, NotFound

MAX_INVITE_DAYS = 30
CODE_ATTEMPTS = 5


def unique_slug(name: str) -> str:
    base = slugify(name)[:120] or "org"
    slug = base
    suffix = 2
    while Organization.objects.filter(slug=slug).exists():
        slug = f"{base}-{suffix}"
        suffix += 1
    return slug


def check_password_strength(password: str, user: User | None = None) -> None:
    try:
        validate_password(password, user)
    except ValidationError as exc:
        raise Invalid(" ".join(exc.messages), field="password") from exc


@transaction.atomic
def register(*, email: str, password: str, display_name: str, org_name: str) -> OrgMember:
    """Create a person, their organisation, and their ownership of it.

    Signing up and starting an organisation are the same act. There is no state
    where an account exists but belongs nowhere.
    """
    email = email.strip().lower()
    try:
        validate_email(email)
    except ValidationError as exc:
        raise Invalid("That does not look like an email address.", field="email") from exc

    if User.objects.filter(email=email).exists():
        raise Conflict("That email address is already registered.", field="email")

    check_password_strength(password)
    user = User.objects.create_user(email=email, password=password, display_name=display_name)
    return found_organization(owner=user, name=org_name)


@transaction.atomic
def found_organization(*, owner: User, name: str) -> OrgMember:
    name = name.strip()
    if not name:
        raise Invalid("Give the organisation a name.", field="org_name")

    org = Organization.objects.create(name=name, slug=unique_slug(name), created_by=owner)
    return OrgMember.objects.create(org=org, user=owner, role=OrgRole.OWNER)


def sign_in(*, email: str, password: str) -> User:
    user = authenticate(username=email.strip().lower(), password=password)
    if user is None:
        # Deliberately vague. Saying which half was wrong tells an attacker
        # which addresses are registered.
        raise Invalid("That email address and password do not match.")
    return user


@transaction.atomic
def issue_invite(
    *,
    actor: OrgMember,
    role: str = OrgRole.MEMBER,
    max_uses: int = 25,
    expires_in_days: int = 7,
    email: str = "",
    restricted: bool = False,
    workspaces: list | None = None,
) -> InviteCode:
    """Create an invite, and email it if it is addressed to somebody.

    There is one kind of invite either way. Giving an address only changes how
    the code is delivered and narrows it to a single use.

    An invite can also decide what the joiner will be able to see. Restricting
    at invite time rather than afterwards means somebody brought in for one
    workspace never gets a moment where the rest is visible.
    """
    if not actor.at_least(OrgRole.ADMIN):
        raise NotAllowed("Only an admin can create an invite code.")
    if role not in INVITABLE_ROLES:
        raise Invalid("An invite cannot grant ownership.", field="role")

    chosen = list(workspaces or [])
    if restricted:
        if role == OrgRole.ADMIN:
            raise Invalid(
                "An admin runs the organisation, so cannot be limited to some of it.",
                field="restricted",
            )
        if not chosen:
            raise Invalid("Choose at least one workspace they can see.", field="workspaces")
        if any(workspace.org_id != actor.org_id for workspace in chosen):
            raise Invalid("That workspace is not in this organisation.", field="workspaces")

    email = email.strip().lower()
    if email:
        try:
            validate_email(email)
        except ValidationError as exc:
            raise Invalid("That does not look like an email address.", field="email") from exc
        if is_member_by_email(actor.org, email):
            raise Conflict("That person is already in this organisation.", field="email")
        max_uses = 1

    if not 1 <= max_uses <= 500:
        raise Invalid("An invite has to allow between 1 and 500 uses.", field="max_uses")
    if not 1 <= expires_in_days <= MAX_INVITE_DAYS:
        raise Invalid(
            f"An invite can last between 1 and {MAX_INVITE_DAYS} days.",
            field="expires_in_days",
        )

    expires_at = timezone.now() + timedelta(days=expires_in_days)

    # The random part collides about never, but a unique index only helps if
    # something retries when it does.
    for _ in range(CODE_ATTEMPTS):
        try:
            with transaction.atomic():
                invite = InviteCode.objects.create(
                    org=actor.org,
                    code=make_code(actor.org.slug),
                    role=role,
                    max_uses=max_uses,
                    expires_at=expires_at,
                    created_by=actor,
                    email=email,
                    restricted=restricted,
                )
                invite.workspaces.set(chosen)
        except IntegrityError:
            continue

        if email:
            send_invite(invite)
        return invite

    raise Conflict("Could not allocate an invite code. Try again.")


def is_member_by_email(org: Organization, email: str) -> bool:
    return OrgMember.objects.active().filter(org=org, user__email=email).exists()


def revoke_invite(*, actor: OrgMember, invite: InviteCode) -> InviteCode:
    if not actor.at_least(OrgRole.ADMIN) or invite.org_id != actor.org_id:
        raise NotAllowed("Only an admin of this organisation can revoke an invite.")
    if invite.revoked_at is None:
        invite.revoked_at = timezone.now()
        invite.save(update_fields=["revoked_at", "updated_at"])
    return invite


@transaction.atomic
def redeem_invite(*, user: User, raw_code: str) -> OrgMember:
    code = normalise_code(raw_code)

    # Locked because two people redeeming the last use at the same moment would
    # otherwise both pass the check.
    invite = InviteCode.objects.select_for_update().filter(code=code).first()
    if invite is None:
        raise NotFound("That code does not match an invite.")
    if invite.revoked_at:
        raise Conflict("That invite has been revoked.")
    if invite.is_expired:
        raise Conflict("That invite has expired.")
    if invite.is_exhausted:
        raise Conflict("That invite has been used up.")

    # An invite sent to one person belongs to that person. A code read out to a
    # room has no address and stays open to whoever hears it.
    if invite.email and invite.email != user.email:
        raise Conflict("That invite was sent to a different email address.")

    existing = OrgMember.objects.filter(org=invite.org, user=user).first()
    if existing and existing.is_active:
        raise Conflict("You are already a member of that organisation.")

    invite.use_count += 1
    invite.save(update_fields=["use_count", "updated_at"])

    if existing:
        existing.deactivated_at = None
        existing.role = invite.role
        existing.restricted = invite.restricted
        existing.save(update_fields=["deactivated_at", "role", "restricted", "updated_at"])
        member = existing
    else:
        member = OrgMember.objects.create(
            org=invite.org, user=user, role=invite.role, restricted=invite.restricted
        )

    apply_invite_access(invite, member)
    return member


def apply_invite_access(invite: InviteCode, member: OrgMember) -> None:
    """Grant exactly what the invite promised, and nothing left over."""
    from domains.workspaces.models import WorkspaceAccess

    WorkspaceAccess.objects.filter(member=member).delete()
    if not invite.restricted:
        return

    WorkspaceAccess.objects.bulk_create(
        WorkspaceAccess(workspace=workspace, member=member)
        for workspace in invite.workspaces.all()
    )


def owner_count(org: Organization) -> int:
    return OrgMember.objects.active().filter(org=org, role=OrgRole.OWNER).count()


@transaction.atomic
def change_role(*, actor: OrgMember, member: OrgMember, role: str) -> OrgMember:
    if member.org_id != actor.org_id:
        raise NotFound("No such member.")
    if not actor.at_least(OrgRole.ADMIN):
        raise NotAllowed("Only an admin can change a role.")
    if role not in OrgRole.values:
        raise Invalid("That is not a role.", field="role")

    # An admin can manage people below them but not their equals, so nobody can
    # quietly strip a peer. Owners are the exception since somebody has to be
    # able to appoint and remove them.
    if not actor.at_least(OrgRole.OWNER):
        if role == OrgRole.OWNER:
            raise NotAllowed("Only an owner can appoint another owner.")
        if not actor.outranks(member.role) and actor.pk != member.pk:
            raise NotAllowed("You cannot change the role of somebody at your own level.")

    if member.role == OrgRole.OWNER and role != OrgRole.OWNER and owner_count(member.org) == 1:
        raise Conflict("An organisation has to keep at least one owner.")

    member.role = role
    member.save(update_fields=["role", "updated_at"])
    return member


@transaction.atomic
def deactivate_member(*, actor: OrgMember, member: OrgMember) -> OrgMember:
    if member.org_id != actor.org_id:
        raise NotFound("No such member.")

    if actor.pk != member.pk:
        if not actor.at_least(OrgRole.ADMIN):
            raise NotAllowed("Only an admin can remove somebody.")
        if not actor.at_least(OrgRole.OWNER) and not actor.outranks(member.role):
            raise NotAllowed("You cannot remove somebody at your own level.")
    if member.role == OrgRole.OWNER and owner_count(member.org) == 1:
        raise Conflict("An organisation has to keep at least one owner.")

    member.deactivated_at = timezone.now()
    member.save(update_fields=["deactivated_at", "updated_at"])
    return member


# A reset link is short lived on purpose. Long enough to fetch an email, not
# long enough to sit in an inbox as a spare key.
RESET_VALID_FOR = timedelta(hours=1)

# Clicking the button twice should not send two emails.
RESET_THROTTLE = timedelta(seconds=60)


def request_password_reset(*, email: str) -> None:
    """Start a reset, and say nothing about whether the address is registered.

    This returns the same way for an address we know and one we do not. Telling
    the difference would turn the form into a way of finding out who has an
    account here.
    """
    user = User.objects.filter(email=email.strip().lower(), is_active=True).first()
    if user is None:
        return

    just_asked = PasswordResetToken.objects.filter(
        user=user, created_at__gt=timezone.now() - RESET_THROTTLE
    ).exists()
    if just_asked:
        return

    token = new_token()
    PasswordResetToken.objects.create(
        user=user,
        token_hash=hash_token(token),
        expires_at=timezone.now() + RESET_VALID_FOR,
    )
    send_password_reset(user, token)


@transaction.atomic
def reset_password(*, token: str, password: str) -> User:
    record = (
        PasswordResetToken.objects.select_for_update()
        .filter(token_hash=hash_token(token.strip()))
        .select_related("user")
        .first()
    )
    if record is None or not record.is_usable:
        raise Invalid(
            "That reset link has expired or has already been used. Ask for another.",
            field="token",
        )

    user = record.user
    check_password_strength(password, user)
    user.set_password(password)
    user.save(update_fields=["password", "updated_at"])

    # Every outstanding link goes, not just the one that was used. Otherwise an
    # older email still in an inbox stays live after the password changed.
    PasswordResetToken.objects.filter(user=user, used_at__isnull=True).update(
        used_at=timezone.now()
    )
    return user


@transaction.atomic
def set_workspace_access(
    *, actor: OrgMember, member: OrgMember, restricted: bool, workspaces: list
) -> OrgMember:
    """Change what somebody already in the organisation can see."""
    from domains.workspaces.models import WorkspaceAccess

    if member.org_id != actor.org_id:
        raise NotFound("No such member.")
    if not actor.at_least(OrgRole.ADMIN):
        raise NotAllowed("Only an admin can change what somebody can see.")
    if restricted and member.at_least(OrgRole.ADMIN):
        raise Invalid(
            "An admin runs the organisation, so cannot be limited to some of it.",
            field="restricted",
        )
    if restricted and not workspaces:
        raise Invalid("Choose at least one workspace they can see.", field="workspaces")
    if any(workspace.org_id != actor.org_id for workspace in workspaces):
        raise Invalid("That workspace is not in this organisation.", field="workspaces")

    member.restricted = restricted
    member.save(update_fields=["restricted", "updated_at"])

    WorkspaceAccess.objects.filter(member=member).delete()
    if restricted:
        WorkspaceAccess.objects.bulk_create(
            WorkspaceAccess(workspace=workspace, member=member) for workspace in workspaces
        )

    return member


@transaction.atomic
def rename_organization(*, actor: OrgMember, name: str) -> Organization:
    """Change what the organisation is called.

    The slug is left alone. It is in every URL people have bookmarked and in
    the address of every workspace under it, so a rename is a display change
    rather than a move.
    """
    if not actor.at_least(OrgRole.ADMIN):
        raise NotAllowed("Only an admin can rename the organisation.")

    name = name.strip()
    if not name:
        raise Invalid("Give the organisation a name.", field="name")

    org = actor.org
    if org.name != name:
        org.name = name
        org.save(update_fields=["name", "updated_at"])
    return org
