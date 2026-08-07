import hashlib

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.db import models

from kernel.models import Record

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
