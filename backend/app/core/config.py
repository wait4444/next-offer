from pydantic_settings import BaseSettings
from pydantic import Field
from typing import List
from functools import lru_cache


class Settings(BaseSettings):
    # 应用
    app_name: str = "智能面试助手"
    app_env: str = "development"
    debug: bool = True
    secret_key: str = "change-me-in-production"
    access_token_expire_minutes: int = 1440  # 24小时
    refresh_token_expire_days: int = 7

    # 数据库
    database_url: str = "postgresql+asyncpg://interview:interview123@localhost:5432/interview_db"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # MinIO
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin123"
    minio_bucket_resumes: str = "resumes"
    minio_bucket_audios: str = "audios"
    minio_secure: bool = False

    # ChromaDB
    chroma_host: str = "localhost"
    chroma_port: int = 8001

    # LLM 提供商
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-chat"

    claude_api_key: str = ""
    claude_base_url: str = "https://api.anthropic.com"
    claude_model: str = "claude-3-5-sonnet-20241022"

    volcengine_api_key: str = ""
    volcengine_base_url: str = "https://ark.cn-beijing.volces.com/api/v3"
    volcengine_model: str = "doubao-pro-32k"

    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o"

    default_llm_provider: str = "deepseek"
    asr_provider: str = "local"
    siliconflow_api_key: str = ""
    siliconflow_asr_model: str = "FunAudioLLM/SenseVoiceSmall"

    # Whisper
    whisper_model_size: str = "medium"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

    # 文件限制
    max_resume_size_mb: int = 10
    max_audio_size_mb: int = 200
    allowed_resume_types: str = "pdf,docx,doc"
    allowed_audio_types: str = "mp3,wav,m4a,flac,ogg,webm"

    # CORS
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",")]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
