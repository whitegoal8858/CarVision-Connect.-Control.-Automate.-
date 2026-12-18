from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from backend.app.core.config import settings
from backend.app.core.logger import logger

Base = declarative_base()

# SQLite needs check_same_thread=False
engine_kwargs = {"echo": settings.DEBUG}
if settings.DATABASE_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_async_engine(settings.DATABASE_URL, **engine_kwargs)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception as e:
            await session.rollback()
            logger.error(f"Database session error: {e}")
            raise
        finally:
            await session.close()


async def init_db() -> None:
    async with engine.begin() as conn:
        # Import models so Base has all metadata registered
        import backend.app.models.conversation  # noqa
        import backend.app.models.task          # noqa
        import backend.app.models.workflow      # noqa
        await conn.run_sync(Base.metadata.create_all)
        
        # Ensure schema migrations for existing SQLite tasks table
        if settings.DATABASE_URL.startswith("sqlite"):
            from sqlalchemy import text
            def migrate_columns(connection):
                cursor = connection.connection.cursor()
                cursor.execute("PRAGMA table_info(tasks)")
                columns = [col[1] for col in cursor.fetchall()]
                migrations = [
                    ("priority", "INTEGER DEFAULT 3"),
                    ("scheduling_decision", "VARCHAR(32) DEFAULT 'ENQUEUE_FIFO'"),
                    ("scheduling_reason", "TEXT"),
                    ("depends_on_task_id", "VARCHAR(36)"),
                    ("preempted_by_task_id", "VARCHAR(36)")
                ]
                for col_name, col_def in migrations:
                    if col_name not in columns:
                        cursor.execute(f"ALTER TABLE tasks ADD COLUMN {col_name} {col_def}")
                connection.connection.commit()
            await conn.run_sync(migrate_columns)
            
        logger.info("Database tables initialized successfully.")
