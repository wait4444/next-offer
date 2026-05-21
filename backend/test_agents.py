"""
阶段二全链路验收测试
测试：意图识别路由 + 5个Agent响应 + 流式输出
运行：cd backend && python test_agents.py
"""
import asyncio
import sys
import os
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.dirname(__file__))

from langchain_core.messages import HumanMessage
from app.agents.orchestrator import orchestrator


async def run_test(label: str, message: str, files: list = []):
    print(f"\n{'='*55}")
    print(f"TEST: {label}")
    print(f"USER: {message}")
    print(f"{'='*55}")

    events = []

    async def callback(payload: dict):
        t = payload.get("type")
        if t == "agent_start":
            print(f"  [ROUTE] -> {payload['agent']}: {payload['message']}")
        elif t == "step":
            print(f"  [STEP {payload.get('progress', 0)}%] {payload['message']}")
        elif t == "stream":
            print(payload["content"], end="", flush=True)
        elif t == "report":
            print(f"\n  [REPORT] type={payload['report_type']}, keys={list(payload.get('data', {}).keys())}")
        events.append(t)

    state = {
        "messages": [HumanMessage(content=message)],
        "session_id": "test-session",
        "user_id": "test-user",
        "files": files,
        "stream_callback": callback,
        "intent": "",
        "sub_intent": "",
        "agent_output": {},
        "final_response": "",
    }

    result = await orchestrator.ainvoke(state)
    intent = result.get("intent", "unknown")
    print(f"\n\n  [DONE] intent={intent}, events={events}")
    return intent


async def main():
    print("=" * 55)
    print("Phase 2 Agent Integration Test")
    print("=" * 55)

    tests = [
        ("通用对话", "你好，我想了解一下面试助手有哪些功能？", []),
        ("简历评估意图识别", "我上传了一份简历，帮我评估一下", [{"filename": "resume.pdf", "type": "resume", "path": "fake/path"}]),
        ("录音分析意图识别", "这是我的面试录音，请帮我分析表现", [{"filename": "interview.mp3", "type": "audio", "path": "fake/path"}]),
        ("面试题生成", "帮我生成一些Python后端的面试题", []),
        ("求职信生成", "帮我写一封求职信，目标是阿里巴巴Java工程师", []),
        ("职业规划", "我是应届生，想做AI方向，请帮我规划职业路径", []),
    ]

    results = {}
    for label, msg, files in tests:
        try:
            intent = await run_test(label, msg, files)
            results[label] = f"OK (intent={intent})"
        except Exception as e:
            results[label] = f"ERROR: {e}"
            print(f"\n  [ERROR] {e}")

    print(f"\n\n{'='*55}")
    print("SUMMARY")
    print(f"{'='*55}")
    for label, status in results.items():
        mark = "PASS" if "OK" in status else "FAIL"
        print(f"  [{mark}] {label}: {status}")

    passed = sum(1 for s in results.values() if "OK" in s)
    print(f"\nTotal: {passed}/{len(tests)} passed")


if __name__ == "__main__":
    asyncio.run(main())
