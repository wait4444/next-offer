"""
WebSocket 对话 API
实现：实时双向通信、LangGraph 驱动、流式结果推送
"""
import json
import asyncio
from typing import List, Dict, Any
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
import sqlalchemy
from sqlalchemy import select
from loguru import logger

from app.core.database import get_db, AsyncSessionLocal
from app.core.security import decode_token
from app.core.llm_gateway import llm_gateway
from app.core.config import settings
from app.models.models import Message, Session, File
from app.agents.orchestrator import orchestrator
from langchain_core.messages import HumanMessage, AIMessage

router = APIRouter(tags=["对话"])


class ConnectionManager:
    def __init__(self):
        # 活跃连接: {session_id: websocket}
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket, session_id: str):
        await websocket.accept()
        self.active_connections[session_id] = websocket

    def disconnect(self, session_id: str):
        if session_id in self.active_connections:
            del self.active_connections[session_id]

    async def send_json(self, session_id: str, data: Dict[str, Any]):
        if session_id in self.active_connections:
            await self.active_connections[session_id].send_json(data)


manager = ConnectionManager()


@router.websocket("/ws/chat/{session_id}")
async def chat_websocket(
    websocket: WebSocket,
    session_id: str,
    token: str = Query(...),
):
    # 1. 鉴权
    try:
        payload = decode_token(token)
        user_id = payload.get("sub")
    except Exception:
        await websocket.close(code=1008)
        return

    await manager.connect(websocket, session_id)
    logger.info(f"[WS] 连接成功: Session={session_id}, User={user_id}")

    try:
        while True:
            # 2. 接收消息
            data = await websocket.receive_text()
            msg_data = json.loads(data)
            content = msg_data.get("content", "").strip()
            file_ids = msg_data.get("files", [])

            if not content and not file_ids:
                continue

            # 3. 准备数据库和历史记录
            async with AsyncSessionLocal() as db:
                # 获取历史记录 (增加到最近20条，增强上下文记忆)
                hist_res = await db.execute(
                    select(Message)
                    .where(Message.session_id == session_id)
                    .order_by(Message.created_at.desc())
                    .limit(20)
                )
                history = hist_res.scalars().all()
                history.reverse()

                # 如果是新对话（历史消息少于2条），尝试自动命名
                if len(history) <= 1:
                    async def auto_title_task(sid: str, user_text: str):
                        try:
                            title_prompt = f"根据以下用户的第一句话，生成一个4-8个字的简短对话标题：\n\n用户：{user_text}\n\n只输出标题内容。"
                            new_title = await llm_gateway.chat([{"role": "user", "content": title_prompt}], max_tokens=20)
                            new_title = new_title.strip().strip('"').strip("'")
                            if new_title:
                                from app.core.database import AsyncSessionLocal
                                from app.models.models import Session as SessionModel
                                import sqlalchemy
                                async with AsyncSessionLocal() as title_db:
                                    await title_db.execute(
                                        sqlalchemy.update(SessionModel)
                                        .where(SessionModel.id == sid)
                                        .values(title=new_title)
                                    )
                                    await title_db.commit()
                                # 通知前端更新标题
                                await manager.send_json(sid, {
                                    "type": "session_update",
                                    "title": new_title
                                })
                        except Exception as e:
                            logger.warning(f"自动命名失败: {e}")
                    
                    asyncio.create_task(auto_title_task(session_id, content))

                langchain_history = []
                for m in history:
                    if m.role == "user":
                        langchain_history.append(HumanMessage(content=m.content))
                    else:
                        langchain_history.append(AIMessage(content=m.content))
                
                # 获取本次上传的文件详情
                files_info = []
                if file_ids:
                    f_res = await db.execute(select(File).where(File.id.in_(file_ids)))
                    files_info = [{"filename": f.filename, "path": f.storage_path, "id": f.id, "type": f.file_type} for f in f_res.scalars().all()]

                # 保存用户消息到数据库
                user_msg = Message(
                    session_id=session_id,
                    role="user",
                    content=content,
                    metadata={"file_ids": file_ids}
                )
                db.add(user_msg)
                await db.commit()

                # 4. 定义流式推送回调
                async def stream_callback(payload: Dict[str, Any]):
                    await manager.send_json(session_id, payload)

                # 5. 调用 LangGraph Orchestrator
                import time
                start_time = time.time()
                initial_state = {
                    "messages": langchain_history + [HumanMessage(content=content)],
                    "session_id": session_id,
                    "user_id": user_id,
                    "files": files_info,
                    "stream_callback": stream_callback
                }

                # 异步运行 Graph
                try:
                    result = await orchestrator.ainvoke(initial_state)
                    status = "success"
                    error_msg = ""
                except Exception as e:
                    result = {"intent": "general_chat", "final_response": f"处理出错: {e}", "agent_output": {}}
                    status = "failed"
                    error_msg = str(e)
                
                duration_ms = int((time.time() - start_time) * 1000)
                
                final_text = result.get("final_response", "")
                agent_type = result.get("intent", "general_chat")
                agent_output = result.get("agent_output", {})

                # 保存 AgentLog
                from app.models.models import AgentLog, EvaluationReport, Question
                agent_log = AgentLog(
                    session_id=session_id,
                    agent_name=agent_type,
                    model_used=settings.default_llm_provider,
                    duration_ms=duration_ms,
                    status=status,
                    error_msg=error_msg
                )
                db.add(agent_log)

                # 保存 EvaluationReport
                if agent_output and agent_type in ["resume_eval", "resume_improve", "audio_analysis", "quiz_gen", "cover_letter", "career_plan"]:
                    report_type_map = {
                        "resume_eval": "resume",
                        "resume_improve": "improve",
                        "audio_analysis": "audio",
                        "quiz_gen": "quiz",
                        "cover_letter": "cover_letter",
                        "career_plan": "career_plan"
                    }
                    score = agent_output.get("overall_score")
                    report = EvaluationReport(
                        session_id=session_id,
                        report_type=report_type_map[agent_type],
                        content=agent_output,
                        score=score
                    )
                    db.add(report)
                
                # 保存入库的 Questions
                if agent_type == "quiz_gen" and "questions" in agent_output:
                    for q in agent_output["questions"]:
                        db_q = Question(
                            category=q.get("type"),
                            difficulty=q.get("difficulty", 2),
                            question_text=q.get("question"),
                            answer_text=q.get("reference_answer"),
                            source="quiz_agent",
                            from_session_id=session_id
                        )
                        db.add(db_q)
                
                if agent_type == "audio_analysis" and "questions" in agent_output:
                    for q in agent_output["questions"]:
                        db_q = Question(
                            question_text=q.get("question"),
                            answer_text=q.get("answer"),
                            source="audio_agent",
                            from_session_id=session_id
                        )
                        db.add(db_q)

                # 6. 保存 AI 回复到数据库
                ai_msg = Message(
                    session_id=session_id,
                    role="assistant",
                    content=final_text,
                    agent_type=agent_type,
                    metadata=agent_output.get("mode") and {
                        "mode": agent_output.get("mode"),
                        "round": agent_output.get("round"),
                        "dimension": agent_output.get("dimension"),
                        "dimension_name": agent_output.get("dimension_name"),
                        "question": agent_output.get("question"),
                        "answers_so_far": agent_output.get("answers_so_far", []),
                    } or None,
                )
                db.add(ai_msg)
                await db.commit()

                # 7. 发送结束标记
                await manager.send_json(session_id, {
                    "type": "done", 
                    "message_id": ai_msg.id, 
                    "agent": agent_type
                })

    except WebSocketDisconnect:
        manager.disconnect(session_id)
        logger.info(f"[WS] 断开连接: Session={session_id}")
    except Exception as e:
        logger.exception(f"[WS] 异常: {e}")
        await manager.send_json(session_id, {"type": "error", "message": str(e)})
        manager.disconnect(session_id)


# 修改 main.py 引入此路由
