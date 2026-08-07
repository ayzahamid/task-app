from ninja import NinjaAPI

from api.auth import router as auth_router
from api.comments import router as comments_router
from api.health import router as health_router
from api.orgs import router as orgs_router
from api.security import django_auth
from api.tasks import router as tasks_router
from api.workspaces import router as workspaces_router
from shared.errors import DomainError

# Session cookies travel on their own, so every write also has to carry a CSRF
# token. Endpoints that sign somebody in swap this for api.security.public,
# which skips the session requirement but keeps the token check.
api = NinjaAPI(title="Task app", version="0.1.0", docs_url="/docs", auth=django_auth)


@api.exception_handler(DomainError)
def on_domain_error(request, exc: DomainError):
    return api.create_response(request, exc.as_payload(), status=exc.status)


api.add_router("/health", health_router, tags=["system"])
api.add_router("/auth", auth_router, tags=["auth"])
api.add_router("/orgs", orgs_router, tags=["orgs"])
api.add_router("/orgs", workspaces_router, tags=["workspaces"])
api.add_router("/orgs", tasks_router, tags=["tasks"])
api.add_router("/orgs", comments_router, tags=["comments"])
