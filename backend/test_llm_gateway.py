#!/usr/bin/env python3
"""
LLM网关验收测试脚本
运行方式：cd backend && python test_llm_gateway.py
"""
import asyncio
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from app.core.llm_gateway import llm_gateway, PROVIDER_CONFIGS


async def test_chat():
    print("=" * 50)
    print("Test LLM Gateway")
    print("=" * 50)

    # 显示提供商状态
    print("\nProvider Status:")
    for name, cfg in PROVIDER_CONFIGS.items():
        status = "OK" if cfg["enabled"] else "Not Configured"
        print(f"  {name}: {status}")

    # 测试同步调用
    print("\nTesting Sync Call (DeepSeek)...")
    messages = [
        {"role": "system", "content": "你是一个简洁的AI助手，回复不超过50字。"},
        {"role": "user", "content": "用一句话介绍自己"},
    ]
    try:
        result = await llm_gateway.chat(messages, provider="deepseek")
        print(f"  OK - Response: {result[:100]}")
    except Exception as e:
        print(f"  Error: {e}")

    # 测试流式调用
    print("\nTesting Stream Call (DeepSeek)...")
    try:
        full = ""
        async for delta in llm_gateway.stream_chat(messages, provider="deepseek"):
            full += delta
            print(delta, end="", flush=True)
        print(f"\n  OK - Stream complete, {len(full)} chars")
    except Exception as e:
        print(f"\n  Error: {e}")

    # 测试JSON模式
    print("\nTesting JSON Mode...")
    json_messages = [
        {"role": "system", "content": "返回JSON格式"},
        {"role": "user", "content": '返回 {"status": "ok", "message": "success"} 这个JSON'},
    ]
    try:
        result = await llm_gateway.chat(json_messages, json_mode=True)
        print(f"  OK - JSON Response: {result[:200]}")
    except Exception as e:
        print(f"  Error: {e}")

    print("\n" + "=" * 50)
    print("Test Complete")


if __name__ == "__main__":
    asyncio.run(test_chat())
