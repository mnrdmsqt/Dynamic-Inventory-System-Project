"""
Alembic environment configuration.

Loads the SQLAlchemy metadata from the app's models so Alembic
can auto-generate migrations.
"""

from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool
from alembic import context

# Import Base and all models so metadata is populated
from app.database import Base
import app.models  # noqa: F401  — ensures all models are registered

# Alembic Config object
config = context.config

# ── Use App Settings for Database URL ───────────────────
from app.config import get_settings
settings = get_settings()
# Alembic's sync engine (pymysql) needs a different driver than the async app (aiomysql)
sync_url = settings.DATABASE_URL.replace("aiomysql", "pymysql")
config.set_main_option("sqlalchemy.url", sync_url)

# Set up loggers
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# MetaData for autogenerate support
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    Configures the context with just a URL and not an Engine.
    Calls to context.execute() emit the given string to the script output.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    Creates an Engine and associates a connection with the context.
    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
