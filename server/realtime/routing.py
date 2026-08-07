from django.urls import path

from realtime.consumers import WorkspaceConsumer

websocket_urlpatterns = [
    path("ws/orgs/<slug:slug>/workspaces/<str:key>", WorkspaceConsumer.as_asgi()),
]
