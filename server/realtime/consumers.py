from channels.generic.websocket import AsyncJsonWebsocketConsumer


class PingConsumer(AsyncJsonWebsocketConsumer):
    """Round trips a message through Redis and back.

    Only here to prove the socket path works end to end. Workspace and task
    consumers replace it once there is something to broadcast.
    """

    group = "ping"

    async def connect(self):
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()
        user = self.scope.get("user")
        await self.send_json(
            {
                "type": "ready",
                "authenticated": bool(user and user.is_authenticated),
            }
        )

    async def disconnect(self, code):
        await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        await self.channel_layer.group_send(
            self.group, {"type": "ping.echo", "payload": content}
        )

    async def ping_echo(self, event):
        await self.send_json({"type": "echo", "payload": event["payload"]})
