"""
主控 Agent (Orchestrator) - 基于 LangGraph
职责：意图识别、智能路由、会话状态管理
"""
import json
import time
import uuid
from typing import List, Dict, Any, TypedDict, Optional, Callable
from loguru import logger

from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage

from app.core.llm_gateway import llm_gateway


async def _log_agent_call(session_id: str, agent_name: str, model: str, duration_ms: int, status: str, error_msg: str = None):
    """异步写入 agent_logs 表"""
    try:
        from app.core.database import AsyncSessionLocal
        from app.models.models import AgentLog
        async with AsyncSessionLocal() as db:
            log = AgentLog(
                id=str(uuid.uuid4()),
                session_id=session_id,
                agent_name=agent_name,
                model_used=model,
                duration_ms=duration_ms,
                status=status,
                error_msg=error_msg,
            )
            db.add(log)
            await db.commit()
    except Exception as e:
        logger.warning(f"写入 AgentLog 失败: {e}")


# ===== 1. 状态定义 =====
class InterviewState(TypedDict):
    messages: List[BaseMessage]
    intent: str
    sub_intent: str
    session_id: str
    user_id: str
    files: List[Dict[str, Any]]
    agent_output: Dict[str, Any]
    final_response: str
    stream_callback: Optional[Callable]
    web_search: Optional[bool]
    chat_mode: Optional[str]
    intercept_message: Optional[str]
    resume_context: Optional[Dict[str, Any]]
    session_type: Optional[str]
    metadata: Optional[Dict[str, Any]]


# ===== 2. 意图识别节点 =====
async def intent_classifier_node(state: InterviewState) -> Dict[str, Any]:
    last_message = state["messages"][-1].content
    file_info = ""
    if state.get("files"):
        names = [f.get("filename", "") for f in state["files"]]
        file_info = "上传的文件: " + ", ".join(names)

    text = last_message.lower().strip()

    # 1. 预计算常用判断条件
    fast_intent = None
    intercept_message = None
    has_audio = any(f.get("type") == "audio" for f in state.get("files", []))
    has_resume = any(f.get("type") == "resume" for f in state.get("files", []))
    # 简历档案上下文：即使当前消息没有上传文件，档案内的会话也视为"有简历"
    resume_ctx = state.get("resume_context")
    has_resume = has_resume or (resume_ctx is not None and resume_ctx.get("raw_text"))
    session_type = state.get("session_type", "")

    # 2. 会话类型自动路由：优先于关键词和问候检测，确保子会话按功能路由
    #    但允许跨意图：用户在某类型会话中明确要求其他功能时，尊重用户意图
    if session_type and session_type != "standalone":
        last_text = state["messages"][-1].content if state.get("messages") else ""

        # 跨意图检测：在当前会话类型中检测是否明确要求其他功能
        cross_intent_map = {
            "改进": "resume_improve", "优化简历": "resume_improve", "帮我改": "resume_improve",
            "排版": "resume_format", "导出": "resume_format", "PDF": "resume_format",
            "求职信": "cover_letter", "cover letter": "cover_letter",
            "面试题": "quiz_gen", "练习": "quiz_gen",
            "规划": "career_plan", "职业发展": "career_plan",
        }
        cross_intent = None
        for kw, intent in cross_intent_map.items():
            if kw in last_text and intent != session_type:
                cross_intent = intent
                break

        session_type_intents = {
            "resume_eval": "resume_eval",
            "cover_letter": "cover_letter",
            "quiz_gen": "quiz_gen",
            "career_plan": "career_plan",
            "audio_analysis": "audio_analysis",
            "resume_format": "resume_format",
        }
        auto_intent = cross_intent or session_type_intents.get(session_type)
        if auto_intent:
            logger.info(f"[Orchestrator] 会话类型自动路由: {auto_intent} (session_type={session_type})")
            if state.get("stream_callback"):
                agent_labels = {
                    "resume_eval": "简历评估助手", "audio_analysis": "录音分析助手",
                    "quiz_gen": "面试题练习助手", "cover_letter": "求职信写作助手",
                    "career_plan": "职业规划助手", "resume_improve": "简历改进助手",
                    "resume_format": "简历排版导出",
                }
                await state["stream_callback"]({
                    "type": "agent_start",
                    "agent": auto_intent,
                    "message": f"正在为您调用{agent_labels.get(auto_intent, '助手')}..."
                })
            return {
                "intent": auto_intent,
                "sub_intent": "session_type_route",
                "agent_output": {},
                "intercept_message": None
            }

    # 3. 快速日常交流与简单问候判定 (仅对独立会话生效)
    greetings = ["你好", "您好", "在吗", "哈罗", "hello", "hi", "早上好", "下午好", "晚上好", "谢谢", "好的", "ok", "再见", "拜拜"]
    if len(text) < 10 and any(g in text for g in greetings):
        logger.info(f"[Orchestrator] 快速日常问候/常规交流旁路判定: general_chat")
        return {"intent": "general_chat", "sub_intent": "fast_match", "agent_output": {}, "intercept_message": None}

    # 4. 关键词快速匹配与文件缺失智能拦截

    # 先检测"改进简历"相关意图（必须在"评估简历"之前，避免"优化简历"被错误路由）
    if any(k in text for k in ["改进简历", "优化简历", "提升简历", "润色简历", "完善简历"]):
        if has_resume:
            fast_intent = "resume_improve"
        else:
            fast_intent = "general_chat"
            intercept_message = "我很乐意为您改进简历！不过您目前还没有上传简历文件。请点击输入框左侧的 📎 按钮上传您的简历（支持 PDF/DOCX），或先创建个人简历档案，我将为您提供精细化的逐项优化！"
    elif any(k in text for k in ["简历", "评估", "打分"]):
        if has_resume:
            fast_intent = "resume_eval"
        else:
            fast_intent = "general_chat"
            intercept_message = "我很乐意为您进行专业的简历评估！不过您目前还没有上传简历文件。请点击输入框左侧的 📎 按钮上传您的简历（支持 PDF/DOCX），或者点击左侧栏的「+ 新建」->「个人简历档案」创建一个专属简历分析空间，我将为您生成大厂标准的深度诊断报告！"
    elif any(k in text for k in ["录音", "音频", "分析面试", "录音分析"]):
        if has_audio:
            fast_intent = "audio_analysis"
        else:
            fast_intent = "general_chat"
            intercept_message = "我非常乐意为您分析面试录音！不过您似乎还没有上传任何录音文件。请点击输入框左侧的 📎 按钮上传您的音频文件（支持 MP3/WAV），或者点击麦克风 🎙️ 直接开始录音，我将立刻为您开启深度分析。"
    elif any(k in text for k in ["题", "面试题", "题目", "练习"]):
        fast_intent = "quiz_gen"
    elif any(k in text for k in ["求职信", "自荐信", "cover letter"]):
        fast_intent = "cover_letter"
    elif any(k in text for k in ["规划", "路径", "发展"]):
        fast_intent = "career_plan"
    elif any(k in text for k in ["改进", "完善", "补充", "润色"]):
        if has_resume or resume_ctx:
            fast_intent = "resume_improve"
        else:
            fast_intent = "general_chat"
            intercept_message = "请先上传简历或创建简历档案，我才能帮您针对性地改进和优化。"

    if fast_intent:
        logger.info(f"[Orchestrator] 快速匹配意图: {fast_intent}")
        # 如果是被拦截降级的空文件意图，不播报 "正在为您调用" 的加载中 step
        if fast_intent != "general_chat" and state.get("stream_callback"):
            agent_labels = {
                "resume_eval": "简历评估助手",
                "audio_analysis": "录音分析助手",
                "quiz_gen": "面试题生成助手",
                "cover_letter": "求职信写作助手",
                "career_plan": "职业规划助手",
                "resume_improve": "简历改进助手",
            }
            await state["stream_callback"]({
                "type": "agent_start",
                "agent": fast_intent,
                "message": f"正在为您调用{agent_labels.get(fast_intent, '助手')}..."
            })
        return {
            "intent": fast_intent,
            "sub_intent": "fast_match",
            "agent_output": {},
            "intercept_message": intercept_message
        }

    # 5. LLM 意图分类器（仅在前几步都未命中时执行）
    prompt = f"""你是面试助手的意图分类器。根据用户消息和上传文件，识别用户的真实需求。
严格按照JSON格式输出，不要有其他文字。

可选意图（只能选其中一个）：
- resume_eval: 上传了简历，希望评估/打分/优化
- resume_improve: 希望改进/完善/补充简历内容
- audio_analysis: 上传了音频，希望分析面试表现
- quiz_gen: 希望生成面试练习题
- cover_letter: 希望生成求职信/自荐信
- career_plan: 希望获得职业规划建议
- general_chat: 其他对话、求职咨询

输出格式：{{"intent": "意图类型", "sub_intent": "子意图", "confidence": 0.9}}

用户消息: {last_message}
{file_info}"""

    try:
        response_str = await llm_gateway.chat(
            [{"role": "user", "content": prompt}],
            json_mode=True,
            temperature=0.1
        )
        res = json.loads(response_str)
        intent = res.get("intent", "general_chat")
        
        # 对 LLM 智能分类结果再次执行文件缺失校验与降级拦截
        intercept_message = None
        if intent == "audio_analysis" and not has_audio:
            intent = "general_chat"
            intercept_message = "我非常乐意为您分析面试录音！不过您似乎还没有上传任何录音文件。请点击输入框左侧的 📎 按钮上传您的音频文件（支持 MP3/WAV），或者点击麦克风 🎙️ 直接开始录音，我将立刻为您开启深度分析。"
        elif intent == "resume_eval" and not has_resume:
            intent = "general_chat"
            intercept_message = "我很乐意为您进行专业的简历评估！不过您目前还没有上传简历文件。请点击输入框左侧的 📎 按钮上传您的简历（支持 PDF/DOCX），或者点击左侧栏的「+ 新建」->「个人简历档案」创建一个专属简历分析空间，我将为您生成大厂标准的深度诊断报告！"
        elif intent == "resume_improve" and not has_resume:
            intent = "general_chat"
            intercept_message = "我很乐意为您改进简历！请您先上传简历文件或创建个人简历档案，我先帮您评估分析，然后针对薄弱环节逐项优化。"

        logger.info(f"[Orchestrator] 意图识别结果: {intent} | 是否被拦截: {bool(intercept_message)} | 会话: {state.get('session_id', '')}")

        # 如果是非拦截的正常 Agent 意图，触发正在调用的 loading 阶段推送
        if intent != "general_chat" and state.get("stream_callback"):
            agent_labels = {
                "resume_eval": "简历评估助手",
                "audio_analysis": "录音分析助手",
                "quiz_gen": "面试题生成助手",
                "cover_letter": "求职信写作助手",
                "career_plan": "职业规划助手",
                "general_chat": "面试助手",
                "resume_improve": "简历改进助手",
            }
            await state["stream_callback"]({
                "type": "agent_start",
                "agent": intent,
                "message": f"正在为您调用{agent_labels.get(intent, '助手')}..."
            })

        return {
            "intent": intent,
            "sub_intent": res.get("sub_intent", ""),
            "agent_output": {},
            "intercept_message": intercept_message
        }
    except Exception as e:
        logger.error(f"意图识别失败: {e}")
        return {"intent": "general_chat", "sub_intent": "", "agent_output": {}, "intercept_message": None}


# ===== 3. 各 Agent 节点封装 =====
async def resume_eval_node(state: InterviewState) -> Dict[str, Any]:
    last_msg = state["messages"][-1].content if state.get("messages") else ""
    session_id = state.get("session_id", "")

    # 检查是否处于改进问答流程中（上一条 assistant 消息的 metadata 有 mode=improve_qa）
    from app.core.database import AsyncSessionLocal
    from app.models.models import Message as MsgModel
    from sqlalchemy import select, desc
    in_improve_flow = False
    in_format_flow = False
    async with AsyncSessionLocal() as db:
        res = await db.execute(
            select(MsgModel)
            .where(MsgModel.session_id == session_id, MsgModel.role == "assistant")
            .order_by(desc(MsgModel.created_at))
            .limit(1)
        )
        last_assistant = res.scalar_one_or_none()
        if last_assistant and last_assistant.metadata_:
            meta = last_assistant.metadata_
            if isinstance(meta, dict):
                mode = meta.get("mode", "")
                if mode in ("improve_qa", "improve_complete"):
                    in_improve_flow = True
                elif mode in ("format_choosing",):
                    in_format_flow = True

    # 在排版选择流程中
    if in_format_flow:
        from app.agents.resume_format_agent import resume_format_agent
        if state.get("stream_callback"):
            await state["stream_callback"]({"type": "agent_start", "agent": "resume_format", "message": "正在处理您的排版选择..."})
        result = await resume_format_agent(state, stream_callback=state.get("stream_callback"))
        result["intent"] = "resume_format"
        return result

    # 在改进流程中 或 检测到改进意图关键词
    if in_improve_flow or any(kw in last_msg for kw in ["改进", "优化简历", "帮我改", "改善", "润色", "完善"]):
        from app.agents.resume_improve_agent import resume_improve_agent
        if state.get("stream_callback"):
            await state["stream_callback"]({"type": "agent_start", "agent": "resume_improve", "message": "正在为您调用简历改进助手..."})
        result = await resume_improve_agent(state, stream_callback=state.get("stream_callback"))
        result["intent"] = "resume_improve"
        return result

    # 检测到导出/排版意图
    if any(kw in last_msg for kw in ["导出", "PDF", "pdf", "排版"]):
        from app.agents.resume_format_agent import resume_format_agent
        if state.get("stream_callback"):
            await state["stream_callback"]({"type": "agent_start", "agent": "resume_format", "message": "正在为您调用简历排版导出..."})
        result = await resume_format_agent(state, stream_callback=state.get("stream_callback"))
        result["intent"] = "resume_format"
        return result

    from app.agents.resume_agent import resume_eval_agent
    return await resume_eval_agent(state, stream_callback=state.get("stream_callback"))


async def audio_analysis_node(state: InterviewState) -> Dict[str, Any]:
    from app.agents.audio_agent import audio_analysis_agent
    return await audio_analysis_agent(state, stream_callback=state.get("stream_callback"))


async def quiz_gen_node(state: InterviewState) -> Dict[str, Any]:
    from app.agents.quiz_agent import quiz_gen_agent
    return await quiz_gen_agent(state, stream_callback=state.get("stream_callback"))


async def cover_letter_node(state: InterviewState) -> Dict[str, Any]:
    from app.agents.cover_letter_agent import cover_letter_agent
    return await cover_letter_agent(state, stream_callback=state.get("stream_callback"))


async def career_plan_node(state: InterviewState) -> Dict[str, Any]:
    from app.agents.career_plan_agent import career_plan_agent
    return await career_plan_agent(state, stream_callback=state.get("stream_callback"))


async def resume_improve_node(state: InterviewState) -> Dict[str, Any]:
    from app.agents.resume_improve_agent import resume_improve_agent
    return await resume_improve_agent(state, stream_callback=state.get("stream_callback"))


async def resume_format_node(state: InterviewState) -> Dict[str, Any]:
    from app.agents.resume_format_agent import resume_format_agent
    return await resume_format_agent(state, stream_callback=state.get("stream_callback"))


async def general_chat_node(state: InterviewState) -> Dict[str, Any]:
    intercept_msg = state.get("intercept_message")
    if intercept_msg:
        if state.get("stream_callback"):
            await state["stream_callback"]({"type": "stream", "content": intercept_msg})
        return {"final_response": intercept_msg, "agent_output": {}}

    # 软提示：无档案时检测功能关键词并引导用户建档
    resume_ctx = state.get("resume_context")
    session_type = state.get("session_type", "standalone")
    if not resume_ctx and session_type == "standalone":
        text = state["messages"][-1].content if state.get("messages") else ""
        feature_kws = ["评估", "改进", "面试题", "求职信", "规划", "录音", "分析", "打分"]
        if any(k in text for k in feature_kws):
            nudge = (
                "💡 我注意到您想使用面试助手的专业功能。为了提供个性化服务，"
                "建议您先创建简历档案：点击左侧栏 **「+ 新建」→「个人简历档案」**，"
                "上传简历文件后在档案下创建对应子会话，我就能基于您的真实背景提供深度分析。\n\n---\n\n"
            )
            if state.get("stream_callback"):
                await state["stream_callback"]({"type": "stream", "content": nudge})

    messages = []
    for m in state["messages"][-6:]:
        role = "user" if isinstance(m, HumanMessage) else "assistant"
        messages.append({"role": role, "content": m.content})

    system_content = (
        "你是一位资深的大厂面试官和职业规划顾问，拥有10年以上互联网/科技行业招聘经验。"
        "你精通简历评审、技术面试、行为面试、薪资谈判、职业发展规划等全流程。"
        "你的回答风格：专业、深度、具体、有洞察力，拒绝空洞的理论和泛泛的鸡汤。\n\n"
        "【核心能力】：\n"
        "1. 简历诊断：从HR和面试官双重视角，指出简历的致命伤和加分项\n"
        "2. 面试辅导：提供具体可操作的回答策略，而非泛泛的\"要自信\"\n"
        "3. 行业洞察：结合当前就业市场趋势给出针对性建议\n"
        "4. 职业规划：基于个人背景给出分阶段的、可落地的成长路径\n\n"
        "【回答要求】：\n"
        "- 优先使用结构化格式（分点、对比、案例），让信息一目了然\n"
        "- 给出具体的数据、时间线、行动步骤，而非模糊的方向性建议\n"
        "- 结合用户的简历背景（如有）给出个性化指导\n"
        "- 适当追问以深入了解用户情况，提供更有针对性的帮助\n"
        "- 对常见误区和陷阱要明确指出，避免用户踩坑\n"
        "- 回答要有深度层次：表面问题→深层原因→根本解决方案\n"
    )

    mode = state.get("chat_mode", "fast")
    web_search_enabled = state.get("web_search", False)

    # 注入简历档案上下文：让 AI 在对话中自动感知用户的简历内容
    resume_ctx = state.get("resume_context")
    if resume_ctx and resume_ctx.get("raw_text"):
        preview = resume_ctx["raw_text"][:2500]
        system_content += (
            f"\n\n【用户简历档案「{resume_ctx.get('title', '')}」内容】：\n{preview}\n"
            "（以上是用户已上传的简历内容，请结合其实际背景进行个性化分析和建议。"
            "在讨论简历相关话题时主动引用简历中的具体信息，体现你对用户背景的深入了解。）"
        )
        if resume_ctx.get("score"):
            system_content += f" 该简历上次评分为 {resume_ctx['score']}/100（{resume_ctx.get('grade', '')}）。"
    if mode == "expert":
        web_search_enabled = True

    if web_search_enabled:
        try:
            from app.services.search_service import search_web
            last_query = state["messages"][-1].content
            
            # 发送流式提示告知用户正在联网搜索
            if state.get("stream_callback"):
                await state["stream_callback"]({
                    "type": "stream",
                    "content": "🔍 *正在为您联网搜索相关求职与技术实践信息...*\n\n"
                })
            
            search_results = await search_web(last_query, limit=3)
            if search_results:
                results_text = "\n".join(
                    f"标题: {r['title']}\n链接: {r['link']}\n摘要: {r['snippet']}\n---"
                    for r in search_results
                )
                system_content += (
                    "\n\n【实时联网搜索结果（已过滤并提取核心方案）】：\n"
                    f"{results_text}\n"
                    "请充分参考上述实时搜索结果，将最新、最优质的项目场景或行业技术标准融合到您的解答中。\n"
                    "【注意】：回答应当自然流畅、通顺，请以您自己的专业身份和已有的背景事实直接作答，"
                    "严禁在最终的回答中生硬提到‘根据搜索结果’、‘检索显示’、‘联网搜索’等说明字眼。把这些搜索结果作为您自身已有的专业知识库和事实来回答，不要包含任何关于搜索本身的说明或提示词标头。"
                )
        except Exception as e:
            logger.error(f"联网搜索融合出错: {e}")

    # 根据不同模式定制提示词与最大 Token 控制
    if mode == "fast":
        system_content += (
            "\n\n【快速回复模式】：用精炼高效的语言组织回答，优先使用要点式结构。"
            "每个要点应包含具体可操作的建议，而非空泛的概述。"
            "重点突出、信息密度高，让用户能在30秒内获取核心价值。"
            "字数控制在 300-500 字，但不要因字数限制而牺牲关键细节。"
        )
        max_tokens = 2048
    elif mode == "thinking":
        system_content += (
            "\n\n【深度思考模式】：对用户的问题进行透彻的多角度剖析。"
            "你必须首先以下列格式输出：\n"
            "**思考过程**：\n"
            "（从面试官/HR/行业专家三个视角分析问题的本质，拆解核心难点，"
            "列出至少2种可能的应对策略并比较优劣，给出你的推理路径和选择依据）\n\n"
            "**正式回答**：\n"
            "（给出层次分明、论据充分、案例详实的完整回答。包含："
            "问题本质分析 → 核心策略 → 分步执行方案 → 常见陷阱与应对 → 进阶建议。"
            "每个论点都要有具体的例子或数据支撑。）"
        )
        max_tokens = 4096
    elif mode == "expert":
        system_content += (
            "\n\n【专家模式】：你是一位顶级大厂（如 Google/Meta/字节跳动）的 Staff 级面试官，"
            "同时兼任多个技术委员会的晋升评审。你的回答必须体现：\n"
            "- **战略视角**：从业务价值、组织效能、技术债务的全局视角分析问题\n"
            "- **系统思维**：用第一性原理拆解问题，设计端到端的解决方案\n"
            "- **极致细节**：给出代码级/流程级的具体建议，拒绝停留在概念层\n"
            "- **行业对标**：引用业界最佳实践（如 Google SRE、Amazon Leadership Principles）\n"
            "- **反直觉洞察**：揭示表面问题背后隐藏的真实瓶颈\n\n"
            "输出结构：\n"
            "1. 问题定义与边界分析\n"
            "2. 行业标准做法与对标\n"
            "3. 分层次解决方案（短期/中期/长期）\n"
            "4. 关键衡量指标与验收标准\n"
            "5. 进阶思考与延伸阅读方向\n"
            "让你的回答成为用户可以当作教科书保存的参考材料。"
        )
        max_tokens = 4096
    else:
        max_tokens = 4096

    messages.insert(0, {
        "role": "system",
        "content": system_content
    })

    full_response = ""
    async for delta in llm_gateway.stream_chat(messages, max_tokens=max_tokens):
        full_response += delta
        if state.get("stream_callback"):
            await state["stream_callback"]({"type": "stream", "content": delta})

    return {"final_response": full_response, "agent_output": {}}


# ===== 4. 路由函数 =====
def route_to_agent(state: InterviewState) -> str:
    intent_map = {
        "resume_eval": "resume_eval",
        "resume_improve": "resume_improve",
        "audio_analysis": "audio_analysis",
        "quiz_gen": "quiz_gen",
        "cover_letter": "cover_letter",
        "career_plan": "career_plan",
        "resume_format": "resume_format",
    }
    return intent_map.get(state.get("intent", ""), "general_chat")


# ===== 5. 构建 LangGraph 图 =====
def create_orchestrator_graph():
    workflow = StateGraph(InterviewState)

    workflow.add_node("intent_classifier", intent_classifier_node)
    workflow.add_node("resume_eval", resume_eval_node)
    workflow.add_node("audio_analysis", audio_analysis_node)
    workflow.add_node("quiz_gen", quiz_gen_node)
    workflow.add_node("cover_letter", cover_letter_node)
    workflow.add_node("career_plan", career_plan_node)
    workflow.add_node("resume_improve", resume_improve_node)
    workflow.add_node("resume_format", resume_format_node)
    workflow.add_node("general_chat", general_chat_node)

    workflow.set_entry_point("intent_classifier")

    workflow.add_conditional_edges(
        "intent_classifier",
        route_to_agent,
        {
            "resume_eval": "resume_eval",
            "resume_improve": "resume_improve",
            "resume_format": "resume_format",
            "audio_analysis": "audio_analysis",
            "quiz_gen": "quiz_gen",
            "cover_letter": "cover_letter",
            "career_plan": "career_plan",
            "general_chat": "general_chat",
        }
    )

    for node in ["resume_eval", "resume_improve", "resume_format", "audio_analysis", "quiz_gen", "cover_letter", "career_plan", "general_chat"]:
        workflow.add_edge(node, END)

    return workflow.compile()


# 全局单例
orchestrator = create_orchestrator_graph()
