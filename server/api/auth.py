from django.contrib.auth import login, logout
from django.middleware.csrf import get_token
from ninja import Router, Schema, Status

from api.schemas import SessionOut
from api.security import public
from domains.identity import operations as identity
from domains.identity.queries import memberships_for

router = Router()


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
    user = identity.sign_in(email=payload.email, password=payload.password)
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


@router.post("/join", response={201: SessionOut})
def join(request, payload: JoinIn):
    identity.redeem_invite(user=request.user, raw_code=payload.code)
    return Status(201, session_for(request.user))
