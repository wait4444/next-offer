"""
求职信生成 Agent
输入：简历 + 目标职位JD + 风格 → 输出个性化求职信
基于评估报告突出候选人核心优势
"""
import json
from typing import Dict, Any, Optional, Callable
from loguru import logger

from app.core.llm_gateway import llm_gateway
from app.services.resume_parser import resume_parser
from app.services.file_service import file_service
from app.services.report_service import load_latest_report, extract_strengths


STYLE_PROMPTS = {
    "formal": "正式严谨风格，适合传统企业、银行、国企，语言规范、逻辑严密",
    "energetic": "热情活力风格，适合互联网、初创公司，语言生动有激情",
    "creative": "专业创意风格，适合设计、媒体、文化类岗位，展现个性与创造力"
}


async def cover_letter_agent(
    state: Dict[str, Any],
    stream_callback: Optional[Callable] = None
) -> Dict[str, Any]:
    """求职信生成 Agent 主函数"""

    async def push(msg: str, progress: int = 0):
        if stream_callback:
            await stream_callback({"type": "step", "agent": "cover_letter", "message": msg, "progress": progress})

    last_msg = state["messages"][-1].content if state.get("messages") else ""
    files = state.get("files", [])
    resume_ctx = state.get("resume_context")  # 简历档案自动注入的上下文

    # 解析参数（风格/语言）
    style = "formal"
    language = "zh"
    if "英文" in last_msg or "english" in last_msg.lower():
        language = "en"
    if "活泼" in last_msg or "热情" in last_msg:
        style = "energetic"
    if "创意" in last_msg or "设计" in last_msg:
        style = "creative"

    await push("正在读取简历信息...", 15)

    resume_text = ""
    if resume_ctx and resume_ctx.get("raw_text"):
        # 优先从简历档案上下文加载
        resume_text = resume_ctx["raw_text"][:2000]
        await push(f"已从简历档案「{resume_ctx.get('title', '')}」加载内容...", 25)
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
        msg = "请先上传简历文件或创建个人简历档案，我才能为您生成基于真实经历的个性化求职信，而非泛泛的模板内容。"
        if stream_callback:
            await stream_callback({"type": "stream", "content": msg})
        return {"intent": "cover_letter", "final_response": msg, "agent_output": {}}

    # 加载评估报告，提取优势用于突出展示
    strengths_section = ""
    session_id = state.get("session_id", "")
    resume_id = resume_ctx.get("resume_id") if resume_ctx else None
    eval_report = await load_latest_report(session_id, resume_id, report_type="resume")
    if eval_report:
        strengths_text = extract_strengths(eval_report)
        if strengths_text:
            strengths_section = f"\n\n候选人经专业评估的核心优势（请重点突出）：\n{strengths_text}"
            await push("已获取评估报告，将重点突出您的核心优势...", 35)
    else:
        if stream_callback:
            await stream_callback({"type": "stream", "content": "💡 *提示：建议先进行简历评估，这样求职信能更精准地突出您的优势。当前将基于简历原文生成。*\n\n"})

    await push(f"正在基于您的简历生成{'中文' if language == 'zh' else '英文'}{STYLE_PROMPTS.get(style, '')}求职信...", 40)

    # 从用户消息中提取 JD（如有）
    jd_hint = ""
    if "职位" in last_msg or "岗位" in last_msg or "JD" in last_msg:
        jd_hint = f"\n用户补充的职位信息：{last_msg}"

    lang_instruction = "请使用中文撰写" if language == "zh" else "Please write in English"
    style_desc = STYLE_PROMPTS.get(style, "正式严谨风格")

    prompt = f"""你是一位专业的职业规划师和文案写手。请【严格基于】以下候选人的真实简历内容，生成一封高质量的个性化求职信。

【重要约束】：
- 所有展示的技能、项目、经历必须来源于下方简历内容，不得编造或臆测
- 如果简历中某方面信息不足，可以适当省略而非用虚构内容填充
- 用具体的项目名称和技术细节体现专业度

写作要求：
- {lang_instruction}
- 风格：{style_desc}
- 字数：500-800字
- 结构：开场白 → 核心优势展示 → 与岗位匹配点 → 诚意表达 → 结语

候选人简历内容：
{resume_text}
{strengths_section}
{jd_hint}

请直接输出求职信正文，不要加额外说明。"""

    full_letter = ""
    async for delta in llm_gateway.stream_chat(
        [{"role": "user", "content": prompt}],
        max_tokens=1500
    ):
        full_letter += delta
        if stream_callback:
            await stream_callback({"type": "stream", "content": delta})

    report = {
        "letter": full_letter,
        "style": style,
        "language": language,
        "word_count": len(full_letter)
    }

    if stream_callback:
        await stream_callback({"type": "report", "report_type": "cover_letter", "data": report})

    return {
        "intent": "cover_letter",
        "final_response": full_letter,
        "agent_output": report
    }



