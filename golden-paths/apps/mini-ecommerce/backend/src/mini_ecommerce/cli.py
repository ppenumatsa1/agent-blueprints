import argparse
import json
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config

from mini_ecommerce.api import create_app
from mini_ecommerce.config import DatabaseSettings, Settings
from mini_ecommerce.db import build_engine, session_factory
from mini_ecommerce.seed import seed_products


def main() -> None:
    parser = argparse.ArgumentParser(description="Mini E-commerce database administration")
    parser.add_argument("operation", choices=["migrate", "seed", "openapi"])
    parser.add_argument("--output", type=Path, default=Path("openapi.json"))
    args = parser.parse_args()
    if args.operation == "openapi":
        settings = Settings(
            database_url="postgresql+psycopg://localhost/schema_generation_only",
            db_auth_mode="local",
            entra_audience="schema-generation-only",
            entra_admin_tenant_id=uuid4(),
        )
        app = create_app(settings)
        try:
            args.output.write_text(json.dumps(app.openapi(), indent=2) + "\n", encoding="utf-8")
        finally:
            app.state.engine.dispose()
        return
    database_settings = DatabaseSettings()
    engine = build_engine(database_settings)
    try:
        if args.operation == "migrate":
            config = Config()
            config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
            with engine.begin() as connection:
                config.attributes["connection"] = connection
                command.upgrade(config, "head")
        else:
            with session_factory(engine).begin() as db:
                seed_products(db)
    finally:
        engine.dispose()
