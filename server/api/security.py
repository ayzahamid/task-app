from django.conf import settings
from ninja.security import APIKeyCookie, django_auth

__all__ = ["django_auth", "public"]


class PublicWithCsrf(APIKeyCookie):
    """Lets anyone through, but a write still has to carry a CSRF token.

    Registering and signing in cannot require a session because that is what
    they create. They do still have to prove the request came from our own
    page, otherwise another site could quietly log somebody into an account it
    controls.
    """

    param_name = settings.SESSION_COOKIE_NAME

    def authenticate(self, request, key):
        return request.user


public = PublicWithCsrf()
