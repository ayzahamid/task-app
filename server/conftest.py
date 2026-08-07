from contextlib import contextmanager

import pytest

from domains.identity import operations as identity
from domains.identity.models import OrgMember, User
from domains.tasks import operations as tasks
from domains.workspaces import operations as workspaces
from domains.workspaces.queries import states_of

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


@pytest.fixture(autouse=True)
def channels_in_memory(settings):
    """Broadcasts go to memory, so the suite does not need Redis running.

    Autouse because a write publishes whether or not the test cares, and a
    connection error from the layer would fail tests about something else.
    """
    settings.CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}


@pytest.fixture
def make_user(db):
    def build(email: str = "sam@example.test", password: str = PASSWORD) -> User:
        return User.objects.create_user(email=email, password=password)

    return build


@pytest.fixture
def make_org(db):
    """Registers somebody and returns their ownership of a new organisation."""

    def build(email: str = "ada@example.test", org_name: str = "Acme") -> OrgMember:
        return identity.register(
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
        invite = identity.issue_invite(actor=owner, role=role)
        return identity.redeem_invite(user=user, raw_code=invite.code)

    return build


@pytest.fixture
def sign_in(client):
    def go(member: OrgMember):
        client.force_login(member.user)
        return client

    return go


@pytest.fixture
def workspace(owner):
    return workspaces.create(actor=owner, name="Engineering", key="ENG")


@pytest.fixture
def states(workspace) -> dict:
    return {state.name: state for state in states_of(workspace)}


@pytest.fixture
def make_task(owner, workspace):
    def build(title: str = "Ship the thing", **fields):
        return tasks.create(actor=owner, workspace=workspace, title=title, **fields)

    return build


@pytest.fixture
def move(states, owner):
    """Walks a task to a state through legal moves, so setup stays short."""

    def go(task, name: str, actor=None):
        actor = actor or owner
        if name in {"Done", "Blocked"} and task.state.name != "In progress":
            task = tasks.move_to_state(actor=actor, task=task, state=states["In progress"])
        return tasks.move_to_state(actor=actor, task=task, state=states[name])

    return go
