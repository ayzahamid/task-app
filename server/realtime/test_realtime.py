import pytest
from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.layers import get_channel_layer
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY
from django.contrib.sessions.backends.db import SessionStore

from core.asgi import application
from domains.identity import operations as identity
from domains.workspaces import operations as workspaces
from realtime.consumers import NOT_ALLOWED, NOT_SIGNED_IN
from realtime.events import TASKS, group_for, publish
from realtime.routing import websocket_urlpatterns

# The consumer reads the database from a worker thread, which cannot see a
# test transaction that was never committed. These tests write for real and let
# pytest truncate afterwards.
pytestmark = pytest.mark.django_db(transaction=True)


# Every websocket route sits behind the origin check, so a test that skips this
# is testing the validator rather than the consumer.
BROWSER_ORIGIN = (b"origin", b"http://localhost:3000")


class Anonymous:
    is_authenticated = False


def socket_for(member, slug: str, key: str) -> WebsocketCommunicator:
    """A connection with somebody already signed in.

    Straight at the router, so the user is whoever the test says. Going through
    the whole stack would put the auth middleware in the way, and that is what
    the session test below is for.
    """
    socket = WebsocketCommunicator(
        URLRouter(websocket_urlpatterns), f"/ws/orgs/{slug}/workspaces/{key}"
    )
    socket.scope["user"] = member.user if member else Anonymous()
    return socket


def start_session(user) -> str:
    """The session Django would have written when this person signed in."""
    session = SessionStore()
    session[SESSION_KEY] = str(user.pk)
    session[BACKEND_SESSION_KEY] = "django.contrib.auth.backends.ModelBackend"
    session[HASH_SESSION_KEY] = user.get_session_auth_hash()
    session.save()
    return session.session_key


class TestWhoMayConnect:
    async def test_a_member_gets_in(self, owner, workspace):
        socket = socket_for(owner, owner.org.slug, "ENG")

        connected, _ = await socket.connect()

        assert connected
        assert await socket.receive_json_from() == {"type": "ready"}
        await socket.disconnect()

    async def test_a_signed_out_visitor_is_turned_away(self, owner, workspace):
        socket = socket_for(None, owner.org.slug, "ENG")

        connected, code = await socket.connect()

        assert not connected
        assert code == NOT_SIGNED_IN

    async def test_somebody_from_another_organisation_is_turned_away(
        self, owner, workspace, make_org
    ):
        outsider = await database_sync_to_async(make_org)(
            email="grace@example.test", org_name="Other"
        )
        socket = socket_for(outsider, owner.org.slug, "ENG")

        connected, code = await socket.connect()

        assert not connected
        assert code == NOT_ALLOWED

    async def test_a_restricted_member_cannot_watch_a_workspace_they_lack(
        self, owner, workspace, joiner
    ):
        """The handshake is the only place this can be caught, so it is caught here."""

        @database_sync_to_async
        def restrict():
            elsewhere = workspaces.create(actor=owner, name="Marketing", key="MKT")
            contractor = joiner(email="joe@example.test")
            return identity.set_workspace_access(
                actor=owner, member=contractor, restricted=True, workspaces=[elsewhere]
            )

        contractor = await restrict()
        socket = socket_for(contractor, owner.org.slug, "ENG")

        connected, code = await socket.connect()

        assert not connected
        assert code == NOT_ALLOWED

    async def test_a_restricted_member_can_watch_one_they_were_given(
        self, owner, workspace, joiner
    ):
        @database_sync_to_async
        def restrict():
            contractor = joiner(email="joe@example.test")
            return identity.set_workspace_access(
                actor=owner, member=contractor, restricted=True, workspaces=[workspace]
            )

        socket = socket_for(await restrict(), owner.org.slug, "ENG")

        connected, _ = await socket.connect()

        assert connected
        await socket.disconnect()

    async def test_a_workspace_that_does_not_exist_is_turned_away(self, owner, workspace):
        socket = socket_for(owner, owner.org.slug, "NOPE")

        connected, code = await socket.connect()

        assert not connected
        assert code == NOT_ALLOWED


class TestTheHealthSocket:
    """What /status probes. It has to exist, or that page lies about the app."""

    async def test_it_answers_and_hangs_up(self, settings):
        settings.ALLOWED_HOSTS = ["localhost", "testserver"]
        socket = WebsocketCommunicator(application, "/ws/health", headers=[BROWSER_ORIGIN])

        connected, _ = await socket.connect()
        await socket.send_json_to({"hello": "web"})

        assert connected
        assert await socket.receive_json_from() == {
            "type": "echo",
            "payload": {"hello": "web"},
        }
        assert await socket.receive_output() == {"type": "websocket.close"}

    async def test_it_needs_no_session(self, settings):
        """It says the server is alive, which is not worth a login."""
        settings.ALLOWED_HOSTS = ["localhost", "testserver"]
        socket = WebsocketCommunicator(application, "/ws/health", headers=[BROWSER_ORIGIN])

        connected, _ = await socket.connect()

        assert connected
        await socket.disconnect()


class TestTheRealHandshake:
    """Through the whole stack, so the wiring in asgi.py is covered too."""

    async def test_the_session_cookie_is_what_signs_you_in(self, settings, owner, workspace):
        settings.ALLOWED_HOSTS = ["localhost", "testserver"]
        key = await database_sync_to_async(start_session)(owner.user)

        socket = WebsocketCommunicator(
            application,
            f"/ws/orgs/{owner.org.slug}/workspaces/ENG",
            headers=[
                BROWSER_ORIGIN,
                (b"cookie", f"{settings.SESSION_COOKIE_NAME}={key}".encode()),
            ],
        )

        connected, _ = await socket.connect()

        assert connected
        assert await socket.receive_json_from() == {"type": "ready"}
        await socket.disconnect()

    async def test_no_cookie_means_no_socket(self, settings, owner, workspace):
        settings.ALLOWED_HOSTS = ["localhost", "testserver"]
        socket = WebsocketCommunicator(
            application,
            f"/ws/orgs/{owner.org.slug}/workspaces/ENG",
            headers=[BROWSER_ORIGIN],
        )

        connected, code = await socket.connect()

        assert not connected
        assert code == NOT_SIGNED_IN


class TestWhatArrives:
    async def test_a_change_reaches_the_people_watching(self, owner, workspace, make_task):
        socket = socket_for(owner, owner.org.slug, "ENG")
        await socket.connect()
        await socket.receive_json_from()

        task = await database_sync_to_async(make_task)("Ship it")
        await database_sync_to_async(publish)(
            workspace=workspace, scope=TASKS, actor=owner, task_key=task.key
        )

        assert await socket.receive_json_from() == {
            "type": "changed",
            "scope": TASKS,
            "task": "ENG-1",
            "actor": str(owner.pk),
        }
        await socket.disconnect()

    async def test_a_change_elsewhere_does_not(self, owner, workspace):
        """Groups are per workspace, so this is the proof they stay apart."""
        socket = socket_for(owner, owner.org.slug, "ENG")
        await socket.connect()
        await socket.receive_json_from()

        other = await database_sync_to_async(workspaces.create)(
            actor=owner, name="Marketing", key="MKT"
        )
        await database_sync_to_async(publish)(workspace=other, scope=TASKS, actor=owner)

        assert await socket.receive_nothing(timeout=0.2)
        await socket.disconnect()

    async def test_the_socket_ignores_anything_sent_up_it(self, owner, workspace):
        socket = socket_for(owner, owner.org.slug, "ENG")
        await socket.connect()
        await socket.receive_json_from()

        await socket.send_json_to({"type": "delete_everything"})

        assert await socket.receive_nothing(timeout=0.2)
        await socket.disconnect()


class TestPublishing:
    def test_the_group_is_named_after_the_workspace(self, workspace):
        assert group_for(workspace.pk) == f"workspace.{workspace.pk}"

    def test_a_change_with_nobody_watching_is_harmless(self, workspace, owner):
        publish(workspace=workspace, scope=TASKS, actor=owner)

    def test_a_layer_that_will_not_load_does_not_break_the_write(
        self, settings, workspace, owner
    ):
        """A dropped message costs freshness. A raised one would cost the write."""
        settings.CHANNEL_LAYERS = {"default": {"BACKEND": "nothing.that.exists"}}

        publish(workspace=workspace, scope=TASKS, actor=owner)


class TestTheRoutesAnnounce:
    """Every write into a workspace has to reach the group, or nobody hears it."""

    def listen(self, workspace) -> None:
        async_to_sync(get_channel_layer().group_add)(group_for(workspace.pk), "listener")

    def heard(self) -> dict:
        return async_to_sync(get_channel_layer().receive)("listener")

    def test_creating_a_task(self, owner, workspace, sign_in):
        self.listen(workspace)

        response = sign_in(owner).post(
            f"/api/orgs/{owner.org.slug}/workspaces/ENG/tasks",
            data={"title": "Ship it"},
            content_type="application/json",
        )

        assert response.status_code == 201
        assert self.heard() == {
            "type": "workspace.changed",
            "scope": TASKS,
            "task": "ENG-1",
            "actor": str(owner.pk),
        }

    def test_moving_a_task(self, owner, workspace, make_task, states, sign_in):
        task = make_task()
        self.listen(workspace)

        response = sign_in(owner).post(
            f"/api/orgs/{owner.org.slug}/workspaces/ENG/tasks/{task.key}/state",
            data={"state_id": str(states["In progress"].pk)},
            content_type="application/json",
        )

        assert response.status_code == 200
        assert self.heard()["task"] == task.key

    def test_editing_a_task(self, owner, workspace, make_task, sign_in):
        task = make_task()
        self.listen(workspace)

        response = sign_in(owner).patch(
            f"/api/orgs/{owner.org.slug}/workspaces/ENG/tasks/{task.key}",
            data={"title": "Renamed"},
            content_type="application/json",
        )

        assert response.status_code == 200
        assert self.heard()["scope"] == TASKS

    def test_assigning_a_task(self, owner, workspace, make_task, joiner, sign_in):
        task = make_task()
        member = joiner()
        self.listen(workspace)

        response = sign_in(owner).post(
            f"/api/orgs/{owner.org.slug}/workspaces/ENG/tasks/{task.key}/assignee",
            data={"assignee_id": str(member.pk)},
            content_type="application/json",
        )

        assert response.status_code == 200
        assert self.heard()["task"] == task.key

    def test_deleting_a_task(self, owner, workspace, make_task, sign_in):
        task = make_task()
        self.listen(workspace)

        response = sign_in(owner).delete(
            f"/api/orgs/{owner.org.slug}/workspaces/ENG/tasks/{task.key}"
        )

        assert response.status_code == 200
        assert self.heard()["scope"] == TASKS

    def test_commenting(self, owner, workspace, make_task, sign_in):
        task = make_task()
        self.listen(workspace)

        response = sign_in(owner).post(
            f"/api/orgs/{owner.org.slug}/workspaces/ENG/tasks/{task.key}/comments",
            data={"body": "Looks right"},
            content_type="application/json",
        )

        assert response.status_code == 201
        assert self.heard() == {
            "type": "workspace.changed",
            "scope": "comments",
            "task": task.key,
            "actor": str(owner.pk),
        }

    def test_adding_a_workflow_state(self, owner, workspace, sign_in):
        self.listen(workspace)

        response = sign_in(owner).post(
            f"/api/orgs/{owner.org.slug}/workspaces/ENG/states",
            data={"name": "In review", "kind": "active"},
            content_type="application/json",
        )

        assert response.status_code == 201
        assert self.heard()["scope"] == "workflow"

    def test_a_write_that_was_refused_announces_nothing(self, owner, workspace, sign_in):
        self.listen(workspace)

        response = sign_in(owner).post(
            f"/api/orgs/{owner.org.slug}/workspaces/ENG/tasks",
            data={"title": "   "},
            content_type="application/json",
        )

        assert response.status_code == 422

        # Nothing to wait for if the route stayed quiet, so send something
        # known and check that it is the first thing to arrive.
        publish(workspace=workspace, scope="sentinel")
        assert self.heard()["scope"] == "sentinel"
