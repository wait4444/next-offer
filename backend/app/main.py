"""
FastAPI 应用入口
"""
import uuid
import uvicorn
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
from sqlalchemy import func

from app.core.config import settings
from app.core.database import init_db
from app.api import auth, files, sessions, chat, admin, resumes, user_settings, audio


@asynccontextmanager
async def lifespan(app: FastAPI):
    """启动/关闭生命周期"""
    logger.info("🚀 智能面试助手后端启动...")
    await init_db()
    await _ensure_admin_account()
    await _ensure_llm_providers()
    logger.info("✅ 数据库初始化完成")
    yield
    logger.info("👋 服务关闭")


async def _ensure_admin_account():
    """确保管理员账号存在"""
    from app.core.database import AsyncSessionLocal
    from sqlalchemy import select
    from app.models.models import User
    from app.core.security import hash_password
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.username == "admin"))
        existing = result.scalar_one_or_none()
        if not existing:
            admin_user = User(
                username="admin",
                email="admin@interview-assistant.local",
                password_hash=hash_password("admin"),
                is_admin=True,
                is_active=True,
            )
            db.add(admin_user)
            await db.commit()
            logger.info("✅ 管理员账号已创建 (admin/admin)")


async def _ensure_llm_providers():
    """确保 LLM 提供商种子数据存在"""
    from app.core.database import AsyncSessionLocal
    from sqlalchemy import select
    from app.models.models import LLMProvider
    async with AsyncSessionLocal() as db:
        existing = (await db.execute(select(func.count(LLMProvider.id)))).scalar() or 0
        if existing == 0:
            providers = [
                LLMProvider(id=str(uuid.uuid4()), name="DeepSeek", api_key=settings.deepseek_api_key,
                            base_url=settings.deepseek_base_url, default_model=settings.deepseek_model,
                            enabled=True, priority=1),
                LLMProvider(id=str(uuid.uuid4()), name="Claude", api_key=settings.claude_api_key,
                            base_url=settings.claude_base_url, default_model=settings.claude_model,
                            enabled=True, priority=2),
                LLMProvider(id=str(uuid.uuid4()), name="OpenAI", api_key=settings.openai_api_key,
                            base_url=settings.openai_base_url, default_model=settings.openai_model,
                            enabled=True, priority=3),
                LLMProvider(id=str(uuid.uuid4()), name="Volcengine", api_key=settings.volcengine_api_key,
                            base_url=settings.volcengine_base_url, default_model=settings.volcengine_model,
                            enabled=False, priority=4),
            ]
            db.add_all(providers)
            await db.commit()
            logger.info("✅ LLM 提供商种子数据已创建")


app = FastAPI(
    title="智能面试助手 API",
    description="多Agent协同的大学生求职辅助系统",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS
allowed_origins = settings.cors_origins_list
if "http://localhost:5173" not in allowed_origins:
    allowed_origins.append("http://localhost:5173")
if "http://127.0.0.1:5173" not in allowed_origins:
    allowed_origins.append("http://127.0.0.1:5173")

logger.info(f"🔒 允许的跨域来源: {allowed_origins}")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth.router, prefix="/api/v1")
app.include_router(files.router, prefix="/api/v1")
app.include_router(sessions.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")
app.include_router(resumes.router, prefix="/api/v1")
app.include_router(user_settings.router, prefix="/api/v1")
app.include_router(audio.router, prefix="/api/v1")


@app.get("/", tags=["健康检查"])
async def root():
    return {
        "name": settings.app_name,
        "version": "1.0.0",
        "status": "running",
        "env": settings.app_env,
    }


@app.get("/health", tags=["健康检查"])
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
