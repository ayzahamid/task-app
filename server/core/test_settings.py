"""Settings are parsed at import, so a bad value is a container that never starts.

Nothing else in the suite would catch that: by the time any other test runs,
settings have already loaded successfully. These import a fresh copy under an
environment of their own and look at what came out.
"""

import importlib
import os
import sys
from ipaddress import IPv4Network

import pytest
from django.core.exceptions import ImproperlyConfigured

# Everything the settings module reads. Cleared before each load so a variable
# that happens to be set in the shell cannot decide what a test sees.
READS = (
    "DJANGO_SECRET_KEY",
    "DJANGO_DEBUG",
    "DJANGO_ALLOWED_HOSTS",
    "DATABASE_URL",
    "REDIS_URL",
    "CSRF_TRUSTED_ORIGINS",
    "TRUSTED_PROXIES",
    "BEHIND_TLS_PROXY",
    "RENDER_EXTERNAL_HOSTNAME",
    "APP_BASE_URL",
    "SESSION_COOKIE_SECURE",
)

# The least that has to be true for the module to load at all.
BASELINE = {"DJANGO_SECRET_KEY": "test-key", "DJANGO_DEBUG": "true"}

DEV_SECRET = "dev-only-key-change-me"


@pytest.fixture
def load():
    """Import a fresh copy of the settings under a named environment.

    A fresh import rather than a reload, because reloading runs the module over
    the namespace it already has, and a setting that stops being assigned would
    still be sitting there from the run before.

    The environment is handled here rather than with monkeypatch so that putting
    it back cannot be ordered after this fixture's own cleanup.
    """
    original = {name: os.environ.get(name) for name in READS}

    def apply(values: dict) -> None:
        for name in READS:
            os.environ.pop(name, None)
        os.environ.update(values)

    def go(**environment):
        apply(BASELINE | environment)
        sys.modules.pop("core.settings", None)
        return importlib.import_module("core.settings")

    yield go

    apply({name: value for name, value in original.items() if value is not None})
    sys.modules.pop("core.settings", None)
    importlib.import_module("core.settings")


class TestTrustedProxies:
    def test_a_network_is_parsed(self, load):
        assert load(TRUSTED_PROXIES="172.16.0.0/12").TRUSTED_PROXIES == [
            IPv4Network("172.16.0.0/12")
        ]

    def test_a_bare_address_counts_as_one_host(self, load):
        assert load(TRUSTED_PROXIES="127.0.0.1/32").TRUSTED_PROXIES == [
            IPv4Network("127.0.0.1/32")
        ]

    def test_nothing_configured_trusts_nobody(self, load):
        assert load(TRUSTED_PROXIES="").TRUSTED_PROXIES == []

    def test_a_hostname_is_refused_rather_than_ignored(self, load):
        """The compose file reached for `web` once. It has to fail loudly.

        Skipping what it cannot parse would leave the throttle counting the
        proxy's own address for everybody, which is one shared bucket and a
        lockout for the whole deployment.
        """
        with pytest.raises(ValueError):
            load(TRUSTED_PROXIES="172.16.0.0/12,web")


class TestSecretKey:
    def test_the_repository_key_is_refused_with_debug_off(self, load):
        with pytest.raises(ImproperlyConfigured):
            load(DJANGO_DEBUG="false", DJANGO_SECRET_KEY=DEV_SECRET)

    def test_the_repository_key_is_fine_while_developing(self, load):
        assert load(DJANGO_DEBUG="true", DJANGO_SECRET_KEY=DEV_SECRET).DEBUG

    def test_a_real_key_is_accepted(self, load):
        assert load(DJANGO_DEBUG="false", DJANGO_SECRET_KEY="a-real-one").SECRET_KEY == (
            "a-real-one"
        )


class TestSingleInstance:
    """No Redis means both cross process channels have to become local ones."""

    def test_no_redis_keeps_events_and_counters_in_memory(self, load):
        settings = load(REDIS_URL="")

        assert settings.CHANNEL_LAYERS["default"]["BACKEND"].endswith("InMemoryChannelLayer")
        assert settings.CACHES["default"]["BACKEND"].endswith("LocMemCache")

    def test_a_redis_url_is_used_for_both(self, load):
        settings = load(REDIS_URL="redis://redis:6379/0")

        assert settings.CHANNEL_LAYERS["default"]["BACKEND"].endswith("RedisChannelLayer")
        assert settings.CACHES["default"]["LOCATION"] == "redis://redis:6379/0"


class TestDeployedHost:
    """Render only knows the hostname once the service exists, so it arrives as env."""

    def test_the_render_host_reaches_everything_that_needs_it(self, load):
        settings = load(RENDER_EXTERNAL_HOSTNAME="taskapp.onrender.com")

        assert "taskapp.onrender.com" in settings.ALLOWED_HOSTS
        assert "https://taskapp.onrender.com" in settings.CSRF_TRUSTED_ORIGINS
        # Links in email have no request to ask, so this is the only thing
        # between an invite and a localhost URL in somebody's inbox.
        assert settings.APP_BASE_URL == "https://taskapp.onrender.com"

    def test_an_explicit_base_url_still_wins(self, load):
        settings = load(
            RENDER_EXTERNAL_HOSTNAME="taskapp.onrender.com",
            APP_BASE_URL="https://tasks.example.com",
        )

        assert settings.APP_BASE_URL == "https://tasks.example.com"

    def test_running_anywhere_else_is_unaffected(self, load):
        settings = load()

        assert settings.ALLOWED_HOSTS == ["localhost", "127.0.0.1"]
        assert settings.APP_BASE_URL == "http://localhost:3000"


class TestProxyHeader:
    def test_the_forwarded_scheme_is_believed_when_asked(self, load):
        settings = load(BEHIND_TLS_PROXY="true")

        assert settings.SECURE_PROXY_SSL_HEADER == ("HTTP_X_FORWARDED_PROTO", "https")

    def test_and_ignored_otherwise(self, load):
        """Believing it unasked would let any caller claim their own request was secure."""
        assert not hasattr(load(BEHIND_TLS_PROXY="false"), "SECURE_PROXY_SSL_HEADER")
