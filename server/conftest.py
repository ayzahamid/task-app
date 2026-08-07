from contextlib import contextmanager

import pytest

from domains.identity import ops
from domains.identity.models import OrgMember, User

PASSWORD = "correct-horse-9"


@pytest.fixture
def on_commit(django_capture_on_commit_callbacks):
    """Runs the callbacks that a test transaction would otherwise swallow.

    Anything queued with transaction.on_commit, email in particular, never
    fires under pytest because the test transaction rolls back. Without this a
    test asserting an empty outbox would pass for the wrong reason.
    """

    @contextmanager
    def run():
        with django_capture_on_commit_callbacks(execute=True):
            yield

    return run


@pytest.fixture
def make_user(db):
    def build(email: str = "sam@example.test", password: str = PASSWORD) -> User:
        return User.objects.create_user(email=email, password=password)

    return build


@pytest.fixture
def make_org(db):
    """Registers somebody and returns their ownership of a new organisation."""

    def build(email: str = "ada@example.test", org_name: str = "Acme") -> OrgMember:
        return ops.register(
            email=email, password=PASSWORD, display_name="Ada Lovelace", org_name=org_name
        )

    return build


@pytest.fixture
def owner(make_org) -> OrgMember:
    return make_org()


@pytest.fixture
def joiner(make_user, owner):
    """Somebody in the same organisation as `owner`, at member level."""

    def build(email: str = "grace@example.test", role: str = "member") -> OrgMember:
        user = make_user(email=email)
        invite = ops.issue_invite(actor=owner, role=role)
        return ops.redeem_invite(user=user, raw_code=invite.code)

    return build


@pytest.fixture
def sign_in(client):
    def go(member: OrgMember):
        client.force_login(member.user)
        return client

    return go
