import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


def send_invite(invite) -> None:
    """Email an invite once the transaction that made it has committed.

    Sending inline would be a message about a row that might still roll back,
    and a message that cannot be unsent.
    """
    transaction.on_commit(lambda: deliver_invite(invite))


def deliver_invite(invite) -> None:
    context = {
        "org_name": invite.org.name,
        "inviter": invite.created_by.user.display_name,
        "code": invite.code,
        "role": invite.get_role_display().lower(),
        "join_url": f"{settings.APP_BASE_URL}/join?code={invite.code}",
        "expires_at": invite.expires_at,
    }

    message = EmailMultiAlternatives(
        subject=f"{context['inviter']} invited you to {invite.org.name}",
        body=render_to_string("identity/invite.txt", context),
        to=[invite.email],
    )
    message.attach_alternative(render_to_string("identity/invite.html", context), "text/html")

    try:
        message.send()
    except OSError:
        # The invite itself is already saved and the code still works, so this
        # is worth knowing about but not worth losing anything over.
        logger.exception("invite email failed org=%s to=%s", invite.org.slug, invite.email)


def send_password_reset(user, token: str) -> None:
    """Sent immediately rather than on commit.

    Nothing else is happening in this transaction, and the person is sitting on
    the page waiting for the email.
    """
    context = {
        "name": user.display_name,
        "reset_url": f"{settings.APP_BASE_URL}/reset?token={token}",
        "valid_for": "one hour",
    }

    message = EmailMultiAlternatives(
        subject="Reset your password",
        body=render_to_string("identity/password_reset.txt", context),
        to=[user.email],
    )
    message.attach_alternative(
        render_to_string("identity/password_reset.html", context), "text/html"
    )

    try:
        message.send()
    except OSError:
        logger.exception("password reset email failed to=%s", user.email)
