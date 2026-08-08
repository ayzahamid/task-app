from ipaddress import ip_address

from django.conf import settings
from django.contrib.auth import login, logout
from django.middleware.csrf import get_token
from ninja import Router, Schema, Status

from api.schemas import JoinedOut, SessionOut
from api.security import public
from domains.identity import operations as identity
from domains.identity.queries import memberships_for
from shared import throttle
from shared.errors import DomainError

router = Router()

# Guessing a password should stay slower than a person typing one. Counted two
# ways: by address, so one account cannot be ground down, and by caller, so
# somebody spraying one guess across many accounts is stopped too.
#
# Only failures count. A success that spent budget would let ordinary use lock
# people out, which is the more likely outage of the two.
ATTEMPT_WINDOW = 15 * 60
ATTEMPTS_PER_EMAIL = 10
ATTEMPTS_PER_CALLER = 30

SLOW_DOWN = "Too many attempts. Wait a few minutes and try again."


def from_trusted_proxy(peer: str) -> bool:
    try:
        address = ip_address(peer)
    except ValueError:
        return False

    return any(address in network for network in settings.TRUSTED_PROXIES)


def caller(request) -> str:
    """Whoever is asking, as far as we can trust.

    Every browser reaches this through the Next server, so the peer address is
    that one container for everybody. Counting it would be one shared bucket
    and a queue of ordinary sign ins would close the door on the whole
    deployment.

    So the forwarded address is used, but only when the peer is a proxy we put
    there. Anywhere else it is a header the caller wrote themselves, and
    trusting it would let them pick a fresh bucket per attempt.
    """
    peer = request.META.get("REMOTE_ADDR", "")
    if not from_trusted_proxy(peer):
        return peer or "unknown"

    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    # The client is the first entry. Everything after it is the proxies it
    # passed through on the way here.
    client = forwarded.split(",")[0].strip()
    return client or peer


class RegisterIn(Schema):
    email: str
    password: str
    org_name: str
    display_name: str = ""


class LoginIn(Schema):
    email: str
    password: str


class JoinIn(Schema):
    code: str


class ForgotIn(Schema):
    email: str


class ResetIn(Schema):
    token: str
    password: str


def session_for(user) -> dict:
    return {"user": user, "memberships": list(memberships_for(user))}


@router.get("/csrf", auth=public, response=dict)
def csrf(request):
    """Primes the CSRF cookie. The browser calls this once before its first write."""
    return {"token": get_token(request)}


@router.post("/register", auth=public, response={201: SessionOut})
def register(request, payload: RegisterIn):
    member = identity.register(
        email=payload.email,
        password=payload.password,
        display_name=payload.display_name,
        org_name=payload.org_name,
    )
    login(request, member.user)
    return Status(201, session_for(member.user))


@router.post("/login", auth=public, response=SessionOut)
def sign_in(request, payload: LoginIn):
    by_email = f"login:email:{payload.email.strip().lower()}"
    by_caller = f"login:ip:{caller(request)}"

    throttle.check(by_caller, limit=ATTEMPTS_PER_CALLER, message=SLOW_DOWN)
    throttle.check(by_email, limit=ATTEMPTS_PER_EMAIL, message=SLOW_DOWN)

    try:
        user = identity.sign_in(email=payload.email, password=payload.password)
    except DomainError:
        throttle.record(by_email, window=ATTEMPT_WINDOW)
        throttle.record(by_caller, window=ATTEMPT_WINDOW)
        raise

    # Somebody who got in is not the person the limit is aimed at.
    throttle.forget(by_email)
    login(request, user)
    return session_for(user)


@router.post("/logout", response={204: None})
def sign_out(request):
    logout(request)
    return Status(204, None)


@router.get("/me", response=SessionOut)
def me(request):
    return session_for(request.user)


@router.post("/forgot", auth=public, response={202: dict})
def forgot_password(request, payload: ForgotIn):
    """Always accepted, whether or not the address is registered.

    Answering differently would let anybody use this form to find out who has
    an account.
    """
    identity.request_password_reset(email=payload.email)
    return Status(202, {"sent": True})


@router.post("/reset", auth=public, response=SessionOut)
def reset_password(request, payload: ResetIn):
    user = identity.reset_password(token=payload.token, password=payload.password)
    # Changing the password ends every other session, so signing them in here
    # leaves them with exactly one, on the device they just used.
    login(request, user)
    return session_for(user)


@router.post("/join", response={201: JoinedOut})
def join(request, payload: JoinIn):
    member = identity.redeem_invite(user=request.user, raw_code=payload.code)
    return Status(201, {**session_for(request.user), "joined_slug": member.org.slug})
