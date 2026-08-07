from django.urls import path

from realtime.consumers import HealthConsumer, WorkspaceConsumer

websocket_urlpatterns = [
    path("ws/health", HealthConsumer.as_asgi()),
    path("ws/orgs/<slug:slug>/workspaces/<str:key>", WorkspaceConsumer.as_asgi()),
]
