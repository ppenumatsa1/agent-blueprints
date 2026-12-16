import os
from pathlib import Path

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
ENTRA_CLIENT_CREDENTIAL = {
    "private_key": Path(os.environ["KNOWLEDGE_CERTIFICATE_PATH"]).read_text(),
    "thumbprint": os.environ["KNOWLEDGE_CERTIFICATE_THUMBPRINT"],
}
ENTRA_REDIRECT_URI = os.environ["KNOWLEDGE_REDIRECT_URI"]
PROJECT_ENDPOINT = os.environ["KNOWLEDGE_PROJECT_ENDPOINT"]
AGENT_NAME = os.environ["KNOWLEDGE_AGENT_NAME"]
AGENT_VERSION = os.environ["KNOWLEDGE_AGENT_VERSION"]
SHAREPOINT_HOST = os.environ["KNOWLEDGE_SHAREPOINT_HOST"]
# Private drive IDs are deployment configuration, never client-supplied listing scopes.
DRIVE_IDS = os.environ["KNOWLEDGE_DRIVE_IDS"].split(",")
AI_SCOPES = ["https://ai.azure.com/.default"]
GRAPH_SCOPES = ["https://graph.microsoft.com/Files.Read.All"]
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
    },
}
