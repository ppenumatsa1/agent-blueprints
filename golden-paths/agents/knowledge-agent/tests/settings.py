"""Only selected by the offline Django runner; synthetic values cannot access a cloud."""

from pathlib import Path

SECRET_KEY = "offline-synthetic-fixture-key-not-a-live-credential"  # noqa: S105
DEBUG = False
ALLOWED_HOSTS = ["testserver"]
ROOT_URLCONF = "knowledge_agent.web.urls"
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
]
MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "knowledge_agent.web.views.SecurityHeaders",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": False,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.template.context_processors.csrf",
            ]
        },
        "DIRS": [Path(__file__).parent.parent / "src" / "knowledge_agent" / "web" / "templates"],
    }
]
ENTRA_TENANT_ID = "10000000-0000-4000-8000-000000000001"
ENTRA_CLIENT_ID = "20000000-0000-4000-8000-000000000002"
MANAGED_IDENTITY_CLIENT_ID = "50000000-0000-4000-8000-000000000005"
ENTRA_REDIRECT_URI = "https://testserver/auth/callback"
SHAREPOINT_HOST = "synthetic.sharepoint.com"
AI_SCOPES = ["https://ai.azure.com/.default"]
GRAPH_SCOPES = ["https://graph.microsoft.com/Files.Read.All"]
DRIVE_IDS = ["synthetic-drive"]
SITE_PATH = ""
LIST_IDS = []
PROJECT_ENDPOINT = "https://synthetic.services.ai.azure.com/api/projects/synthetic"
AGENT_NAME = "synthetic-agent"
AGENT_VERSION = "1"
KB_MCP_ENDPOINT = ""
MCP_DIAGNOSTIC_ENABLED = False
MCP_DIAGNOSTIC_REVISION = "synthetic-revision"
MCP_DIAGNOSTIC_EXPECTATIONS = {}
TELEMETRY_ENABLED = False
TELEMETRY_CONNECTION_STRING = ""
NATIVE_READ_PROBE_ENABLED = False
USE_TZ = True
