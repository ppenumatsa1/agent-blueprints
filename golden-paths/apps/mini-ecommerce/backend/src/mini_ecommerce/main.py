import logging

from mini_ecommerce.api import create_app
from mini_ecommerce.config import Settings

logging.basicConfig(level=logging.INFO, format="%(message)s")
settings = Settings()
app = create_app(settings)

if settings.applicationinsights_connection_string:
    from azure.monitor.opentelemetry import configure_azure_monitor
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor

    configure_azure_monitor(
        connection_string=settings.applicationinsights_connection_string,
        enable_live_metrics=False,
        instrumentation_options={
            "fastapi": {"enabled": False},
            "psycopg2": {"enabled": False},
            "requests": {"enabled": False},
            "urllib": {"enabled": False},
            "urllib3": {"enabled": False},
        },
    )
    FastAPIInstrumentor.instrument_app(app, excluded_urls="health/live,health/ready")
    SQLAlchemyInstrumentor().instrument(engine=app.state.engine)
