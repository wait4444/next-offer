import sys
import json
import asyncio
import threading
import traceback
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.models.models import Question, EvaluationReport

# MCP Protocol Version supported by this server
MCP_PROTOCOL_VERSION = "2024-11-05"

# Input Queue for reading lines from stdin in a background thread safely on Windows
input_queue = asyncio.Queue()

def stdin_reader_thread(loop):
    """
    Background thread to read stdin line by line.
    This prevents blocking the main asyncio event loop, which is critical on Windows.
    """
    try:
        for line in sys.stdin:
            if not line:
                break
            loop.call_soon_threadsafe(input_queue.put_nowait, line)
    except Exception as e:
        sys.stderr.write(f"Stdin reader thread error: {e}\n")
        sys.stderr.flush()

def send_response(response_dict):
    """Writes a JSON-RPC response to stdout as a single line."""
    sys.stdout.write(json.dumps(response_dict) + "\n")
    sys.stdout.flush()

def send_error(req_id, code, message, data=None):
    """Writes a JSON-RPC error response to stdout."""
    res = {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {
            "code": code,
            "message": message
        }
    }
    if data:
        res["error"]["data"] = data
    send_response(res)

async def handle_list_tools(req_id):
    """Returns the list of available MCP tools."""
    tools = [
        {
            "name": "search_questions",
            "description": "从 2,040 道多专业深度面试题库中进行检索。支持学科门类、专业子类和关键字模糊检索。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "description": "学科门类（如：计算机与软件工程, 金融与经济学, 电子与通信工程, 市场营销与商科 等）"
                    },
                    "sub_category": {
                        "type": "string",
                        "description": "具体专业子类（如：Java, Python, Go, C++, 前端开发, 投资银行, 量化分析, 数字营销 等）"
                    },
                    "query": {
                        "type": "string",
                        "description": "模糊检索关键字，匹配题目文本和参考答案"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "返回结果的最大条数，默认 10 条，上限 50 条"
                    }
                }
            }
        },
        {
            "name": "get_question_detail",
            "description": "获取某道面试题的完整文本、参考答案、标签、学科分类和难度等级。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "id": {
                        "type": "string",
                        "description": "面试题的唯一UUID"
                    }
                },
                "required": ["id"]
            }
        },
        {
            "name": "list_evaluation_reports",
            "description": "获取候选人的最近面试评估报告列表，包含成绩、报告类型（如 resume, audio 等）和生成时间。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "返回报告条数限制，默认 5 条"
                    }
                }
            }
        },
        {
            "name": "add_interview_question",
            "description": "向面试题库中手动添加一道高质量的新面试真题和解答，便于后续面试模拟调用。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "description": "学科门类（如：计算机与软件工程, 金融与经济学 等）"
                    },
                    "sub_category": {
                        "type": "string",
                        "description": "具体子分类（如：Java, 量化分析 等）"
                    },
                    "question_text": {
                        "type": "string",
                        "description": "面试问题的主要描述内容"
                    },
                    "answer_text": {
                        "type": "string",
                        "description": "推荐参考答案或核心评分要点"
                    },
                    "difficulty": {
                        "type": "integer",
                        "description": "题目难度级别（1-5星）"
                    },
                    "tags": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "题目标签列表，如 ['高频', '系统设计']"
                    }
                },
                "required": ["question_text", "category", "sub_category"]
            }
        }
    ]
    send_response({
        "jsonrpc": "2.0",
        "id": req_id,
        "result": {
            "tools": tools
        }
    })

async def handle_call_tool(req_id, tool_name, arguments):
    """Executes the specific tool logic and returns the result in MCP payload format."""
    try:
        if tool_name == "search_questions":
            category = arguments.get("category")
            sub_category = arguments.get("sub_category")
            query = arguments.get("query")
            limit = min(int(arguments.get("limit", 10)), 50)

            async with AsyncSessionLocal() as db:
                stmt = select(Question)
                if category:
                    stmt = stmt.where(Question.category == category)
                if sub_category:
                    stmt = stmt.where(Question.sub_category == sub_category)
                if query:
                    stmt = stmt.where(
                        Question.question_text.ilike(f"%{query}%") | 
                        Question.answer_text.ilike(f"%{query}%")
                    )
                stmt = stmt.limit(limit)
                res = await db.execute(stmt)
                questions = res.scalars().all()

                q_list = []
                for q in questions:
                    q_list.append({
                        "id": q.id,
                        "category": q.category,
                        "sub_category": q.sub_category,
                        "difficulty": q.difficulty,
                        "question_text": q.question_text,
                        "answer_text": q.answer_text[:200] + "..." if q.answer_text else "",
                        "tags": q.tags or []
                    })

                send_response({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(q_list, ensure_ascii=False, indent=2)
                            }
                        ]
                    }
                })

        elif tool_name == "get_question_detail":
            question_id = arguments.get("id")
            async with AsyncSessionLocal() as db:
                stmt = select(Question).where(Question.id == question_id)
                res = await db.execute(stmt)
                q = res.scalar_one_or_none()

                if not q:
                    send_error(req_id, -32602, f"未找到 ID 为 {question_id} 的题目")
                    return

                q_detail = {
                    "id": q.id,
                    "category": q.category,
                    "sub_category": q.sub_category,
                    "difficulty": q.difficulty,
                    "question_text": q.question_text,
                    "answer_text": q.answer_text,
                    "tags": q.tags or [],
                    "created_at": q.created_at.isoformat() if q.created_at else None
                }

                send_response({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(q_detail, ensure_ascii=False, indent=2)
                            }
                        ]
                    }
                })

        elif tool_name == "list_evaluation_reports":
            limit = int(arguments.get("limit", 5))
            async with AsyncSessionLocal() as db:
                stmt = select(EvaluationReport).order_by(EvaluationReport.created_at.desc()).limit(limit)
                res = await db.execute(stmt)
                reports = res.scalars().all()

                r_list = []
                for r in reports:
                    r_list.append({
                        "id": r.id,
                        "session_id": r.session_id,
                        "report_type": r.report_type,
                        "score": float(r.score) if r.score is not None else None,
                        "content_summary": str(r.content)[:250] + "...",
                        "created_at": r.created_at.isoformat() if r.created_at else None
                    })

                send_response({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(r_list, ensure_ascii=False, indent=2)
                            }
                        ]
                    }
                })

        elif tool_name == "add_interview_question":
            category = arguments.get("category")
            sub_category = arguments.get("sub_category")
            question_text = arguments.get("question_text")
            answer_text = arguments.get("answer_text")
            difficulty = int(arguments.get("difficulty", 2))
            tags = arguments.get("tags", [])

            async with AsyncSessionLocal() as db:
                new_q = Question(
                    category=category,
                    sub_category=sub_category,
                    question_text=question_text,
                    answer_text=answer_text,
                    difficulty=difficulty,
                    tags=tags,
                    source="mcp"
                )
                db.add(new_q)
                await db.commit()
                await db.refresh(new_q)

                send_response({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": f"成功添加新题！题目 ID: {new_q.id}"
                            }
                        ]
                    }
                })
        else:
            send_error(req_id, -32601, f"未知的 MCP 工具: {tool_name}")

    except Exception as e:
        sys.stderr.write(f"Error calling tool {tool_name}: {e}\n{traceback.format_exc()}\n")
        sys.stderr.flush()
        send_error(req_id, -32603, f"执行工具出错: {str(e)}")

async def handle_request(line):
    """Parses and dispatches a JSON-RPC request line."""
    try:
        req = json.loads(line)
    except ValueError:
        send_error(None, -32700, "解析 JSON 失败")
        return

    req_id = req.get("id")
    method = req.get("method")
    params = req.get("params", {})

    if not method:
        # It's a notification, or malformed
        return

    # 1. initialize Handshake
    if method == "initialize":
        send_response({
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {
                    "tools": {}
                },
                "serverInfo": {
                    "name": "interview-assistant-mcp",
                    "version": "1.0.0"
                }
            }
        })
    elif method == "notifications/initialized":
        # Handshake confirmation notification, no reply needed
        pass
    
    # 2. List available tools
    elif method == "tools/list":
        await handle_list_tools(req_id)
        
    # 3. Call specific tool
    elif method == "tools/call":
        tool_name = params.get("name")
        arguments = params.get("arguments", {})
        await handle_call_tool(req_id, tool_name, arguments)
    
    # 4. Fallback for unsupported methods
    else:
        send_error(req_id, -32601, f"不支持的方法: {method}")

async def main():
    """Main asynchronous loop to process stdin lines from background thread queue."""
    sys.stderr.write("Model Context Protocol (MCP) Server starting...\n")
    sys.stderr.flush()

    # Start the stdin background reader thread
    loop = asyncio.get_running_loop()
    threading.Thread(target=stdin_reader_thread, args=(loop,), daemon=True).start()

    # Listen to queue and handle messages sequentially
    while True:
        try:
            line = await input_queue.get()
            if not line:
                break
            await handle_request(line)
        except Exception as e:
            sys.stderr.write(f"Main loop error: {e}\n{traceback.format_exc()}\n")
            sys.stderr.flush()

if __name__ == "__main__":
    asyncio.run(main())
