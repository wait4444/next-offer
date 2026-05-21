#!/usr/bin/env python3
"""
本地开发模式 - 使用SQLite替代PostgreSQL，跳过MinIO/Redis/ChromaDB
用于在Docker就绪之前的快速开发验证
"""
import os
import sys

# 设置环境变量覆盖，使用本地SQLite
os.environ.setdefault('DATABASE_URL', 'sqlite+aiosqlite:///./dev_local.db')
os.environ.setdefault('REDIS_URL', '')
os.environ.setdefault('MINIO_ENDPOINT', '')
os.environ.setdefault('CHROMA_HOST', '')
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('DEBUG', 'true')
os.environ.setdefault('SECRET_KEY', 'dev-secret-key-not-for-production')
os.environ.setdefault('ACCESS_TOKEN_EXPIRE_MINUTES', '1440')

# 加载 .env 中的 LLM API 密钥
from pathlib import Path
env_file = Path(__file__).parent / '.env'
if env_file.exists():
    for line in env_file.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            k, v = line.split('=', 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
