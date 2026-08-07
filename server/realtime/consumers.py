from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from domains.identity.queries import membership_in
from domains.workspaces.queries import visible_workspace
from realtime.events import group_for

# Close codes above 4000 are ours to define. The browser reads them to decide
# whether reconnecting is worth trying.
NOT_SIGNED_IN = 4401
NOT_ALLOWED = 4403


class HealthConsumer(AsyncJsonWebsocketConsumer):
    """Answers once so a probe can time the round trip, then hangs up.

    No session and no group, because it carries nothing worth protecting. It
    closes after replying so it cannot be held open, which is the only thing an
    endpoint this open could be used for.
    """

    async def connect(self):
        await self.accept()

    async def receive_json(self, content, **kwargs):
        await self.send_json({"type": "echo", "payload": content})
        await self.close()


class WorkspaceConsumer(AsyncJsonWebsocketConsumer):
    """Watches one workspace on behalf of one person.

    Access is checked at the handshake and the socket joins a group named after
    the workspace, so nothing is ever sent to a connection that was not allowed
    to open. What arrives afterwards is only a note that something changed.
    """

    group = None

    async def connect(self):
        user = self.scope.get("user")
        if user is None or not user.is_authenticated:
            await self.close(code=NOT_SIGNED_IN)
            return

        route = self.scope["url_route"]["kwargs"]
        workspace_id = await self.find(user, route["slug"], route["key"])
        if workspace_id is None:
            await self.close(code=NOT_ALLOWED)
            return

        self.group = group_for(workspace_id)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()
        await self.send_json({"type": "ready"})

    async def disconnect(self, code):
        if self.group:
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        """Nothing a client sends means anything here.

        The socket carries changes outward. Every write goes over HTTP, where it
        is already validated, so accepting one here would be a second door into
        the same room.
        """

    async def workspace_changed(self, event):
        await self.send_json(
            {
                "type": "changed",
                "scope": event["scope"],
                "task": event.get("task"),
                "actor": event.get("actor"),
            }
        )

    @database_sync_to_async
    def find(self, user, slug: str, key: str):
        member = membership_in(user, slug)
        if member is None:
            return None

        workspace = visible_workspace(member, key)
        return workspace.pk if workspace else None
