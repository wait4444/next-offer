"""
职业规划 Agent
输入：简历 + 目标方向 + 评估数据 → 输出 3/5/10年路径规划
基于评估报告的强弱维度提供针对性建议
"""
import json
from typing import Dict, Any, Optional, Callable
from loguru import logger

from app.core.llm_gateway import llm_gateway
from app.services.resume_parser import resume_parser
from app.services.file_service import file_service
from app.services.report_service import load_latest_report, extract_strengths, extract_weaknesses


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
    resume_ctx = state.get("resume_context")  # 简历档案自动注入的上下文

    await push("正在分析您的职业背景...", 20)

    resume_text = ""
    if resume_ctx and resume_ctx.get("raw_text"):
        # 优先从简历档案上下文加载
        resume_text = resume_ctx["raw_text"][:2000]
        await push(f"已从简历档案「{resume_ctx.get('title', '')}」加载背景...", 30)
    else:
        resume_file = next(
            (f for f in files if any(f["filename"].endswith(ext) for ext in [".pdf", ".docx", ".doc"])),
            None
        )
        if resume_file:
            try:
                file_data = file_service.get_file(resume_file["path"])
                parse_result = resume_parser.parse(file_data, resume_file["filename"])
                if parse_result["parse_success"]:
                    resume_text = parse_result["raw_text"][:2000]
            except Exception as e:
                logger.error(f"简历读取失败: {e}")

    if not resume_text:
        msg = "请先上传简历文件或创建个人简历档案，我才能基于您的真实背景进行针对性的职业规划分析。"
        if stream_callback:
            await stream_callback({"type": "stream", "content": msg})
        return {"intent": "career_plan", "final_response": msg, "agent_output": {}}

    # 加载评估报告，融入强弱维度分析
    eval_section = ""
    session_id = state.get("session_id", "")
    resume_id = resume_ctx.get("resume_id") if resume_ctx else None
    eval_report = await load_latest_report(session_id, resume_id, report_type="resume")
    if eval_report:
        strengths = extract_strengths(eval_report)
        weaknesses = extract_weaknesses(eval_report)
        score = eval_report.get("overall_score", "")
        grade = eval_report.get("grade", "")
        eval_section = f"\n\n【简历评估数据（已通过专业评估，总分 {score}/100，等级 {grade}）】："
        if strengths:
            eval_section += f"\n可深耕方向（高分维度）：\n{strengths}"
        if weaknesses:
            eval_section += f"\n待提升方向（薄弱维度）：\n{weaknesses}"
        await push("已获取评估数据，将融入规划建议...", 40)

    await push("正在基于您的简历生成职业发展路径规划...", 45)

    prompt = f"""你是一位资深的职业规划顾问，拥有10年以上招聘和职业发展指导经验。
请【严格基于】以下候选人的真实简历信息，提供一份全面、实用的职业发展规划。

【重要约束】：
- 所有分析和建议必须基于下方简历中体现的真实技能、项目经历和教育背景
- 技能评估要引用简历中具体的技术栈和项目经验作为佐证
- 薪资预期必须基于候选人当前真实水平，而非泛泛的行业平均值
- 如果有信息不足的部分，说明"建议补充XX信息后可进一步评估"，而非臆测

候选人简历内容：
{resume_text}
{eval_section}

用户需求/目标方向：{last_msg}

请提供以下内容：
1. 当前能力评估（基于简历中的真实技能和项目，分析技能段位与竞争力）
2. 3年目标（基于现有技术栈的延伸方向、核心技能提升路径、具体行动计划）
3. 5年目标（基于现有背景可达的职级/方向、里程碑事件）
4. 10年目标（职业顶点展望，基于当前起点的合理推演）
5. 薪资预期（基于候选人当前水平的行业参照区间）
6. 近期行动清单（本月/本季度可以立即去做的3件具体事项）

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
        "has_resume": bool(resume_text)
    }

    if stream_callback:
        await stream_callback({"type": "report", "report_type": "career_plan", "data": report})

    return {
        "intent": "career_plan",
        "final_response": full_plan,
        "agent_output": report
    }
