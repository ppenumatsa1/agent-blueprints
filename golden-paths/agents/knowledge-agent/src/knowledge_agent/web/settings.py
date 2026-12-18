import json
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

SECRET_KEY = os.environ["KNOWLEDGE_SESSION_SECRET"]
DEBUG = False
ALLOWED_HOSTS = os.environ["KNOWLEDGE_ALLOWED_HOSTS"].split(",")
ROOT_URLCONF = "knowledge_agent.web.urls"
WSGI_APPLICATION = "knowledge_agent.web.wsgi.application"
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "knowledge_agent.web.views.SecurityHeaders",
]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(Path(os.environ["KNOWLEDGE_DATA_DIR"]) / "knowledge.sqlite3"),
        "OPTIONS": {"timeout": 30},
    }
}
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [Path(__file__).parent / "templates"],
        "APP_DIRS": False,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.template.context_processors.csrf",
            ]
        },
    }
]
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 3600
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
CSRF_COOKIE_SECURE = True
CSRF_TRUSTED_ORIGINS = [f"https://{host}" for host in ALLOWED_HOSTS]
SECURE_SSL_REDIRECT = True
SECURE_REDIRECT_EXEMPT = [r"^healthz$"]
# Enable only behind a trusted ingress that overwrites this header.
if os.environ.get("KNOWLEDGE_TRUSTED_TLS_PROXY") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 31536000
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
ENTRA_TENANT_ID = os.environ["KNOWLEDGE_TENANT_ID"]
ENTRA_CLIENT_ID = os.environ["KNOWLEDGE_CLIENT_ID"]
MANAGED_IDENTITY_CLIENT_ID = os.environ["KNOWLEDGE_MANAGED_IDENTITY_CLIENT_ID"]
ENTRA_REDIRECT_URI = os.environ["KNOWLEDGE_REDIRECT_URI"]
PROJECT_ENDPOINT = os.environ.get("KNOWLEDGE_PROJECT_ENDPOINT", "")
AGENT_NAME = os.environ.get("KNOWLEDGE_AGENT_NAME", "")
AGENT_VERSION = os.environ.get("KNOWLEDGE_AGENT_VERSION", "")
KB_MCP_ENDPOINT = os.environ.get("KNOWLEDGE_KB_MCP_ENDPOINT", "")
SHAREPOINT_HOST = os.environ["KNOWLEDGE_SHAREPOINT_HOST"]
# Private drive IDs are deployment configuration, never client-supplied listing scopes.
DRIVE_IDS = [drive for drive in os.environ.get("KNOWLEDGE_DRIVE_IDS", "").split(",") if drive]
SITE_PATH = os.environ.get("KNOWLEDGE_SITE_PATH", "")
LIST_IDS = [value for value in os.environ.get("KNOWLEDGE_LIST_IDS", "").split(",") if value]
AI_SCOPES = ["https://ai.azure.com/.default"]
GRAPH_SCOPES = ["https://graph.microsoft.com/Files.Read.All"]
MCP_DIAGNOSTIC_ENABLED = os.environ.get("KNOWLEDGE_MCP_DIAGNOSTIC") == "1"
MCP_DIAGNOSTIC_REVISION = os.environ.get("CONTAINER_APP_REVISION", "unknown")
TELEMETRY_ENABLED = os.environ.get("KNOWLEDGE_TELEMETRY_ENABLED") == "1"
TELEMETRY_CONNECTION_STRING = os.environ.get("KNOWLEDGE_TELEMETRY_CONNECTION_STRING", "")
NATIVE_READ_PROBE_ENABLED = os.environ.get("KNOWLEDGE_NATIVE_READ_PROBE") == "1"
MCP_DIAGNOSTIC_EXPECTATIONS: dict[str, list[str]] = {}
if MCP_DIAGNOSTIC_ENABLED:
    _raw_expectations = os.environ.get("KNOWLEDGE_MCP_DIAGNOSTIC_EXPECTATIONS", "{}")
    if len(_raw_expectations) > 16 * 1024:
        raise ImproperlyConfigured("Invalid diagnostic filename expectations.")
    try:
        _expectations = json.loads(_raw_expectations)
    except (ValueError, RecursionError):
        raise ImproperlyConfigured("Invalid diagnostic filename expectations.") from None
    if (
        not isinstance(_expectations, dict)
        or set(_expectations) - {"finance", "hr", "operations"}
        or any(
            not isinstance(names, list)
            or len(names) > 8
            or any(
                not isinstance(name, str)
                or not 1 <= len(name) <= 256
                or any(ord(char) < 32 or char in "/\\" for char in name)
                for name in names
            )
            for names in _expectations.values()
        )
    ):
        raise ImproperlyConfigured("Invalid diagnostic filename expectations.")
    MCP_DIAGNOSTIC_EXPECTATIONS = _expectations
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {
        "azure": {"level": "WARNING"},
        "msal": {"level": "WARNING"},
        "openai": {"level": "WARNING"},
        "httpx": {"level": "WARNING"},
        "knowledge_agent.web.diagnostics": {"level": "INFO"},
        "knowledge_agent.web.tracing": {"level": "INFO"},
        "knowledge_agent.web.grounding": {"level": "INFO"},
    },
}
