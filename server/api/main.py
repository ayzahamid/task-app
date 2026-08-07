from ninja import NinjaAPI

from api.health import router as health_router
from kernel.errors import DomainError

api = NinjaAPI(title="Task app", version="0.1.0", docs_url="/docs")


@api.exception_handler(DomainError)
def on_domain_error(request, exc: DomainError):
    return api.create_response(request, exc.as_payload(), status=exc.status)


api.add_router("/health", health_router, tags=["system"])
