"""
职业规划 Agent
输入：简历 + 目标方向 → 输出 3/5/10年路径规划
"""
import json
from typing import Dict, Any, Optional, Callable
from loguru import logger

from app.core.llm_gateway import llm_gateway
from app.services.resume_parser import resume_parser
from app.services.file_service import file_service


async def career_plan_agent(
    state: Dict[str, Any],
    stream_callback: Optional[Callable] = None
) -> Dict[str, Any]:
    """职业规划 Agent 主函数"""

    async def push(msg: str, progress: int = 0):
        if stream_callback:
            await stream_callback({"type": "step", "agent": "career_plan", "message": msg, "progress": progress})

    last_msg = state["messages"][-1].content if state.get("messages") else ""
    files = state.get("files", [])

    await push("正在分析您的职业背景...", 20)

    resume_text = ""
    resume_file = next(
        (f for f in files if any(f["filename"].endswith(ext) for ext in [".pdf", ".docx", ".doc"])),
        None
    )
    if resume_file:
        try:
            file_data = file_service.get_file(resume_file["path"])
            parse_result = resume_parser.parse(file_data, resume_file["filename"])
            if parse_result["parse_success"]:
                resume_text = parse_result["raw_text"][:1500]
        except Exception as e:
            logger.error(f"简历读取失败: {e}")

    await push("正在生成职业发展路径规划...", 45)

    prompt = f"""你是一位资深的职业规划顾问，拥有10年以上招聘和职业发展指导经验。
请根据候选人信息，提供一份全面、实用的职业发展规划。

候选人背景：
{resume_text if resume_text else '（暂无简历，请基于一般大学生情况规划）'}

用户需求/目标方向：{last_msg}

请提供以下内容：
1. 当前能力评估（技能段位、竞争力分析）
2. 3年目标（岗位、核心技能提升、行动计划）
3. 5年目标（职级/方向、里程碑事件）
4. 10年目标（职业顶点展望）
5. 薪资预期（当前/3年/5年区间，基于行业数据）
6. 近期行动清单（本月/本季度可以立即去做的3件事）

语言风格：专业而温暖，鼓励性。"""

    full_plan = ""
    async for delta in llm_gateway.stream_chat(
        [{"role": "user", "content": prompt}],
        max_tokens=2000
    ):
        full_plan += delta
        if stream_callback:
            await stream_callback({"type": "stream", "content": delta})

    report = {
        "plan": full_plan,
        "has_resume": bool(resume_file)
    }

    if stream_callback:
        await stream_callback({"type": "report", "report_type": "career_plan", "data": report})

    return {
        "intent": "career_plan",
        "final_response": full_plan,
        "agent_output": report
    }
