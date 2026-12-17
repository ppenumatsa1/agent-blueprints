import os

from django.core.wsgi import get_wsgi_application

from knowledge_agent.web.tracing import start_native_tracing

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "knowledge_agent.web.settings")
application = get_wsgi_application()
start_native_tracing()
