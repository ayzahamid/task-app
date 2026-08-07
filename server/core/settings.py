import os
from ipaddress import ip_network
from pathlib import Path
from urllib.parse import urlparse

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def env_bool(name: str, default: bool = False) -> bool:
    return env(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


DEV_SECRET = "dev-only-key-change-me"
SECRET_KEY = env("DJANGO_SECRET_KEY", DEV_SECRET)
DEBUG = env_bool("DJANGO_DEBUG", False)

# Anything signed with a key that is in the repository can be forged by anybody
# who has read it, sessions included. Refusing to start is the only safe answer,
# because the alternative is running and looking fine.
if not DEBUG and SECRET_KEY == DEV_SECRET:
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY before running with DEBUG off.")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

# Render names the host after the service is created, so it is not something
# that can be written down here or in the blueprint. It is handed over at run
# time instead, and the three settings that need it all read it from there.
RENDER_HOST = env("RENDER_EXTERNAL_HOSTNAME")
if RENDER_HOST:
    ALLOWED_HOSTS.append(RENDER_HOST)

# Caddy sits in front and speaks plain HTTP to us, so without this Django
# decides every request is insecure and marks the session cookie accordingly.
# Safe only because nothing but Caddy can reach the port it proxies to.
if env_bool("BEHIND_TLS_PROXY"):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# No admin, no staticfiles, no messages. The UI is Next and the API is Ninja,
# so none of them have anything to serve.
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "channels",
    "shared",
    "domains.identity",
    "domains.workspaces",
    "domains.tasks",
    "domains.comments",
    "realtime",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
]

ROOT_URLCONF = "core.urls"
ASGI_APPLICATION = "core.asgi.application"
WSGI_APPLICATION = None

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
            ]
        },
    }
]


def database_from_url(url: str) -> dict[str, object]:
    parts = urlparse(url)
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": parts.path.lstrip("/"),
        "USER": parts.username or "",
        "PASSWORD": parts.password or "",
        "HOST": parts.hostname or "",
        "PORT": str(parts.port or ""),
        "CONN_MAX_AGE": 60,
        "ATOMIC_REQUESTS": True,
    }


DATABASES = {
    "default": database_from_url(
        env("DATABASE_URL", "postgres://taskapp:taskapp@postgres:5432/taskapp")
    )
}

# Redis carries two things across processes: which sockets are watching a
# workspace, and how many times an address has tried to sign in. Both only need
# to travel when there is more than one process to travel between.
#
# Setting this empty says there is not. A single instance then keeps both in
# memory, which is one less service to run and one less thing to be down. It is
# also a ceiling: a second process would not see the first one's events, so
# anything that scales out has to point this at a real Redis again.
REDIS_URL = env("REDIS_URL", "redis://redis:6379/0")

if REDIS_URL:
    CHANNEL_LAYERS = {
        "default": {
            "BACKEND": "channels_redis.core.RedisChannelLayer",
            "CONFIG": {
                "hosts": [
                    {
                        "address": REDIS_URL,
                        # A waiting consumer holds a blocking read open for five
                        # seconds at a time. redis 8 gives every socket a five
                        # second read timeout by default, so the two land
                        # together and an idle socket is dropped about a minute
                        # after it opens. This has to be the longer of the pair.
                        "socket_timeout": 30,
                        "socket_keepalive": True,
                    }
                ]
            },
        }
    }
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
        }
    }
else:
    CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

AUTH_USER_MODEL = "identity.User"

AUTHENTICATION_BACKENDS = ["django.contrib.auth.backends.ModelBackend"]

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

SESSION_ENGINE = "django.contrib.sessions.backends.cached_db"
SESSION_COOKIE_NAME = "taskapp_session"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", not DEBUG)
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14

CSRF_COOKIE_NAME = "taskapp_csrf"
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", "http://localhost:3000")
if RENDER_HOST:
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_HOST}")

# Whose X-Forwarded-For we believe. Only things we put in front of this: the
# Next server here, and whatever terminates TLS in a deployment. From anywhere
# else the header is just something the caller typed.
#
# Networks rather than addresses, because a container's address is assigned
# when it starts and nobody wants to chase it. Parsed here so a typo stops the
# server instead of quietly trusting nothing.
TRUSTED_PROXIES = [ip_network(entry, strict=False) for entry in env_list("TRUSTED_PROXIES")]

# Plain SMTP in every environment. Locally that points at mailpit; in
# production at a provider such as Resend, whose SMTP endpoint takes the API
# key as the password. Nothing in the code branches on which one it is.
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "mailpit")
EMAIL_PORT = int(env("EMAIL_PORT", "1025"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", False)
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "Task app <hello@taskapp.test>")

# Used to build links inside emails, where there is no request to ask. A link
# that opens the wrong host is worse than no email, so the deployed host wins
# over the local default unless somebody names one explicitly.
APP_BASE_URL = env(
    "APP_BASE_URL", f"https://{RENDER_HOST}" if RENDER_HOST else "http://localhost:3000"
).rstrip("/")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LANGUAGE_CODE = "en-gb"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(levelname)s %(name)s %(message)s"}},
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "plain"},
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django.db.backends": {"level": "WARNING"},
    },
}
