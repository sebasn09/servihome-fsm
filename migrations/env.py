"""Alembic environment.

The migrations use the development database, unless the caller sets another one in
`config.attributes["database_url"]`, as the automated tests do.
"""

from logging.config import fileConfig
from typing import Any

from alembic import context

from app.core.database import DEVELOPMENT_DATABASE, create_database_engine, sqlite_url
from app.models import Base
from app.models.base import UtcDateTime

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def render_item(type_: str, item: Any, _autogen_context: Any) -> str | bool:
    """Keep the generated migrations independent from the application code."""
    if type_ == "type" and isinstance(item, UtcDateTime):
        return "sa.DateTime()"
    return False


options: dict[str, Any] = {
    "target_metadata": Base.metadata,
    # SQLite needs to recreate a table for most changes to its columns and constraints.
    "render_as_batch": True,
    "render_item": render_item,
}
url = config.attributes.get("database_url") or sqlite_url(DEVELOPMENT_DATABASE)

if context.is_offline_mode():
    context.configure(url=url, literal_binds=True, **options)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_database_engine(url)
    with engine.connect() as connection:
        context.configure(connection=connection, **options)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
