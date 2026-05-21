import asyncio
import sys
import os

# Add the current directory to sys.path so we can import app
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.core.database import AsyncSessionLocal
from app.api.auth import RegisterRequest, register

async def test_register():
    async with AsyncSessionLocal() as db:
        req = RegisterRequest(username="123", email="XecsSdWhMi@lusia.asia", password="123456")
        try:
            res = await register(req, db)
            await db.commit()
            print(res)
        except Exception as e:
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_register())
