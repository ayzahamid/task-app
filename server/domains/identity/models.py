import hashlib

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models import Q
from django.utils import timezone

from shared.models import Record

# Assigned once at sign up and stored, so a person keeps the same colour even
# if they change their email later.
AVATAR_COLORS = [
    "#e5484d",
    "#e5844d",
    "#e5c84d",
    "#5fce7a",
    "#3b9eff",
    "#7c6bff",
    "#c96bff",
    "#ff6ba8",
]


def pick_avatar_color(email: str) -> str:
    digest = hashlib.sha256(email.strip().lower().encode()).digest()
    return AVATAR_COLORS[digest[0] % len(AVATAR_COLORS)]


class UserManager(BaseUserManager["User"]):
    use_in_migrations = True

    def create_user(self, email: str, password: str, display_name: str = "") -> "User":
        if not email:
            raise ValueError("An email address is required.")

        email = self.normalize_email(email).strip().lower()
        user = self.model(
            email=email,
            display_name=display_name.strip() or email.split("@")[0],
            avatar_color=pick_avatar_color(email),
        )
        user.set_password(password)
        user.save(using=self._db)
        return user


class User(Record, AbstractBaseUser):
    """A person. Deliberately thin.

    Roles and access live on OrgMember, not here, so the same person can be an
    admin in one organisation and a guest in another. There is no permissions
    framework attached for the same reason.
    """

    email = models.EmailField(unique=True)
    display_name = models.CharField(max_length=120)
    avatar_color = models.CharField(max_length=7)
    timezone = models.CharField(max_length=64, default="UTC")
    is_active = models.BooleanField(default=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["display_name"]

    class Meta:
        ordering = ["display_name"]

    def __str__(self) -> str:
        return self.email

    @property
    def initials(self) -> str:
        parts = [p for p in self.display_name.split() if p]
        if not parts:
            return self.email[:2].upper()
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()


class OrgRole(models.TextChoices):
    OWNER = "owner", "Owner"
    ADMIN = "admin", "Admin"
    MEMBER = "member", "Member"
    GUEST = "guest", "Guest"


# Higher outranks lower. Permission checks compare these rather than listing
# roles at every call site.
ROLE_RANK = {
    OrgRole.GUEST: 0,
    OrgRole.MEMBER: 1,
    OrgRole.ADMIN: 2,
    OrgRole.OWNER: 3,
}

# Ownership is transferred, never handed out by a link.
INVITABLE_ROLES = [OrgRole.ADMIN, OrgRole.MEMBER, OrgRole.GUEST]


class Organization(Record):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="founded_orgs"
    )

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class OrgMemberQuerySet(models.QuerySet["OrgMember"]):
    def active(self):
        return self.filter(deactivated_at__isnull=True)

    def with_user(self):
        return self.select_related("user", "org")


class OrgMember(Record):
    """A person's identity inside one organisation.

    Everything that records who did something points here rather than at User,
    so removing somebody from an organisation leaves their history intact and
    the same person can hold different roles in different organisations.
    """

    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships"
    )
    role = models.CharField(max_length=16, choices=OrgRole.choices, default=OrgRole.MEMBER)
    # False means this person sees every workspace, which is the normal case.
    # True means they see only the ones granted to them, one row at a time.
    restricted = models.BooleanField(default=False)
    deactivated_at = models.DateTimeField(null=True, blank=True)

    objects = OrgMemberQuerySet.as_manager()

    class Meta:
        ordering = ["user__display_name"]
        constraints = [
            models.UniqueConstraint(fields=["org", "user"], name="one_membership_per_org")
        ]
        indexes = [models.Index(fields=["user", "org"], name="idx_member_user_org")]

    def __str__(self) -> str:
        return f"{self.user.email} in {self.org.slug}"

    @property
    def is_active(self) -> bool:
        return self.deactivated_at is None

    def outranks(self, role: str) -> bool:
        return ROLE_RANK[self.role] > ROLE_RANK[role]

    def at_least(self, role: str) -> bool:
        return ROLE_RANK[self.role] >= ROLE_RANK[role]

    @property
    def sees_every_workspace(self) -> bool:
        # An admin has to be able to run the place, so restricting one would be
        # a contradiction. Only members and guests can be held to a list.
        return not self.restricted or self.at_least(OrgRole.ADMIN)


class InviteCodeQuerySet(models.QuerySet["InviteCode"]):
    def usable(self):
        return self.filter(revoked_at__isnull=True, expires_at__gt=timezone.now()).filter(
            use_count__lt=models.F("max_uses")
        )


class InviteCode(Record):
    """A short code someone types in to join.

    Stored in the clear, unlike a long emailed token, because the point is that
    you can read it out loud. What limits the damage is that it expires, has a
    use count, and can be revoked, not that it is secret forever.
    """

    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="invites")
    code = models.CharField(max_length=24, unique=True)
    role = models.CharField(max_length=16, choices=OrgRole.choices, default=OrgRole.MEMBER)
    # Set when the code was emailed to one person rather than made to be shared.
    # Only that address can redeem it; a blank one is open to anybody with the
    # code.
    email = models.EmailField(blank=True)
    # Whether whoever redeems this lands restricted, and to which workspaces.
    # Held on the invite so the decision made at invite time survives until
    # somebody actually joins.
    restricted = models.BooleanField(default=False)
    workspaces = models.ManyToManyField(
        "workspaces.Workspace", blank=True, related_name="invites"
    )
    max_uses = models.PositiveIntegerField(default=25)
    use_count = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField()
    created_by = models.ForeignKey(
        OrgMember, on_delete=models.CASCADE, related_name="created_invites"
    )
    revoked_at = models.DateTimeField(null=True, blank=True)

    objects = InviteCodeQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(max_uses__gte=1), name="invite_allows_one_use"),
            models.CheckConstraint(
                condition=Q(use_count__lte=models.F("max_uses")),
                name="invite_use_count_within_limit",
            ),
        ]
        indexes = [models.Index(fields=["org", "-created_at"], name="idx_invite_org_recent")]

    def __str__(self) -> str:
        return self.code

    @property
    def is_expired(self) -> bool:
        return self.expires_at <= timezone.now()

    @property
    def is_exhausted(self) -> bool:
        return self.use_count >= self.max_uses

    @property
    def is_usable(self) -> bool:
        return not (self.is_expired or self.is_exhausted or self.revoked_at)


class PasswordResetToken(Record):
    """One chance to set a new password.

    Only the hash is stored. It expires, it works once, and using it burns
    every other outstanding token for the same person.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reset_tokens"
    )
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"], name="idx_reset_user_recent"),
        ]

    def __str__(self) -> str:
        return f"Reset for {self.user_id}"

    @property
    def is_expired(self) -> bool:
        return self.expires_at <= timezone.now()

    @property
    def is_usable(self) -> bool:
        return self.used_at is None and not self.is_expired
