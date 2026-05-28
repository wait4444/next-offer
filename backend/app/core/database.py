from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from app.core.config import settings
from loguru import logger


_is_sqlite = settings.database_url.startswith("sqlite")
_engine_kwargs = dict(echo=settings.debug)
if not _is_sqlite:
    _engine_kwargs.update(pool_pre_ping=True, pool_size=10, max_overflow=20)

engine = create_async_engine(settings.database_url, **_engine_kwargs)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    """FastAPI 依赖注入：获取数据库Session"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    """初始化数据库表（开发环境用，生产用alembic）"""
    from app.models import models  # noqa
    import sqlalchemy
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        
        # 确保现有表中添加了索引以进行数据库层面的性能优化
        indexes_to_create = [
            ("idx_sessions_user_id", "sessions", "user_id"),
            ("idx_sessions_resume_id", "sessions", "resume_id"),
            ("idx_messages_session_id", "messages", "session_id"),
            ("idx_files_session_id", "files", "session_id"),
            ("idx_files_user_id", "files", "user_id"),
            ("idx_evaluation_reports_session_id", "evaluation_reports", "session_id"),
            ("idx_questions_category", "questions", "category"),
            ("idx_questions_difficulty", "questions", "difficulty"),
            ("idx_questions_simhash", "questions", "simhash"),
            ("idx_agent_logs_session_id", "agent_logs", "session_id"),
            ("idx_resumes_user_id", "resumes", "user_id"),
        ]
        for idx_name, tbl_name, col_name in indexes_to_create:
            try:
                await conn.execute(
                    sqlalchemy.text(f"CREATE INDEX IF NOT EXISTS {idx_name} ON {tbl_name} ({col_name});")
                )
                logger.info(f"确保索引存在: {idx_name} on {tbl_name}({col_name})")
            except Exception as ex:
                logger.warning(f"自动创建索引 {idx_name} 失败 (使用SQLite等不支持该语法的数据库或无权限): {ex}")
    logger.info("数据库表及自适应索引初始化完成")
