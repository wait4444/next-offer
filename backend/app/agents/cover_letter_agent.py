"""
求职信生成 Agent
输入：简历 + 目标职位JD + 风格 → 输出个性化求职信
"""
import json
from typing import Dict, Any, Optional, Callable
from loguru import logger

from app.core.llm_gateway import llm_gateway
from app.services.resume_parser import resume_parser
from app.services.file_service import file_service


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

    await push(f"正在生成{'中文' if language == 'zh' else '英文'}{STYLE_PROMPTS.get(style, '')}求职信...", 40)

    # 从用户消息中提取 JD（如有）
    jd_hint = ""
    if "职位" in last_msg or "岗位" in last_msg or "JD" in last_msg:
        jd_hint = f"\n用户补充的职位信息：{last_msg}"

    lang_instruction = "请使用中文撰写" if language == "zh" else "Please write in English"
    style_desc = STYLE_PROMPTS.get(style, "正式严谨风格")

    prompt = f"""你是一位专业的职业规划师和文案写手。请根据以下简历内容，生成一封高质量的求职信。

写作要求：
- {lang_instruction}
- 风格：{style_desc}
- 字数：500-800字
- 结构：开场白 → 核心优势展示 → 与岗位匹配点 → 诚意表达 → 结语

候选人简历摘要：
{resume_text if resume_text else '（未提供简历，请根据一般应届生情况撰写）'}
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



