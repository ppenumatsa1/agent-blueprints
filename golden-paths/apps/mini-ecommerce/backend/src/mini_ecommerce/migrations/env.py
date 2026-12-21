from alembic import context
from sqlalchemy import Connection, text

from mini_ecommerce.config import DatabaseSettings
from mini_ecommerce.db import build_engine
from mini_ecommerce.models import Base


def migrate(connection: Connection) -> None:
    # Serialize release migrations; version inspection and DDL share the lock.
    connection.execute(text("SELECT pg_advisory_xact_lock(1835626085)"))
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


provided = context.config.attributes.get("connection")
if provided is not None:
    migrate(provided)
elif context.is_offline_mode():
    raise RuntimeError("Use an authorized live migration connection; offline SQL is unsupported")
else:
    engine = build_engine(DatabaseSettings())
    try:
        with engine.begin() as connection:
            migrate(connection)
    finally:
        engine.dispose()
