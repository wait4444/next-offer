"""
LLM多模型网关
支持：DeepSeek (主力) / Claude (备用) / 火山引擎 (预留) / OpenAI GPT (预留)
特性：自动降级、流式输出、Token统计
"""
from typing import AsyncIterator, List, Dict, Any, Optional
from openai import AsyncOpenAI
import anthropic
from loguru import logger
from app.core.config import settings


# ===== 提供商配置 =====
PROVIDER_CONFIGS: Dict[str, Dict] = {
    "deepseek": {
        "api_key": settings.deepseek_api_key,
        "base_url": settings.deepseek_base_url,
        "model": settings.deepseek_model,
        "priority": 1,
        "enabled": bool(settings.deepseek_api_key),
        "client_type": "openai_compat",  # 使用openai SDK兼容
    },
    "claude": {
        "api_key": settings.claude_api_key,
        "base_url": settings.claude_base_url,
        "model": settings.claude_model,
        "priority": 2,
        "enabled": bool(settings.claude_api_key),
        "client_type": "anthropic",
    },
    "volcengine": {
        "api_key": settings.volcengine_api_key,
        "base_url": settings.volcengine_base_url,
        "model": settings.volcengine_model,
        "priority": 3,
        "enabled": bool(settings.volcengine_api_key),
        "client_type": "openai_compat",
    },
    "openai": {
        "api_key": settings.openai_api_key,
        "base_url": settings.openai_base_url,
        "model": settings.openai_model,
        "priority": 4,
        "enabled": bool(settings.openai_api_key),
        "client_type": "openai_compat",
    },
}


def _get_openai_client(provider: str) -> AsyncOpenAI:
    cfg = PROVIDER_CONFIGS[provider]
    return AsyncOpenAI(api_key=cfg["api_key"], base_url=cfg["base_url"])


def _get_active_providers(preferred: str) -> List[str]:
    """返回按优先级排序的可用提供商列表，preferred排第一"""
    active = [p for p, c in PROVIDER_CONFIGS.items() if c["enabled"]]
    active.sort(key=lambda p: (p != preferred, PROVIDER_CONFIGS[p]["priority"]))
    return active


class LLMGateway:
    """统一LLM调用网关"""

    async def chat(
        self,
        messages: List[Dict[str, str]],
        provider: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        json_mode: bool = False,
    ) -> str:
        """同步调用（内部await），自动降级"""
        preferred = provider or settings.default_llm_provider
        providers = _get_active_providers(preferred)

        if not providers:
            raise RuntimeError("没有可用的LLM提供商，请检查API Key配置")

        last_error = None
        for p in providers:
            try:
                logger.info(f"[LLMGateway] 使用提供商: {p}")
                return await self._call_provider(p, messages, temperature, max_tokens, json_mode)
            except Exception as e:
                logger.warning(f"[LLMGateway] {p} 调用失败: {e}，尝试下一个...")
                last_error = e

        raise RuntimeError(f"所有LLM提供商均失败，最后错误: {last_error}")

    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        provider: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> AsyncIterator[str]:
        """流式输出，返回文本delta片段的异步生成器"""
        preferred = provider or settings.default_llm_provider
        providers = _get_active_providers(preferred)

        if not providers:
            raise RuntimeError("没有可用的LLM提供商")

        p = providers[0]  # 流式只用第一个
        cfg = PROVIDER_CONFIGS[p]
        logger.info(f"[LLMGateway] 流式调用提供商: {p}")

        if cfg["client_type"] == "openai_compat":
            client = _get_openai_client(p)
            extra = {}
            if p == "deepseek":
                extra = {}  # DeepSeek支持标准参数
            stream = await client.chat.completions.create(
                model=cfg["model"],
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
                **extra,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta

        elif cfg["client_type"] == "anthropic":
            client = anthropic.AsyncAnthropic(api_key=cfg["api_key"])
            # Claude流式
            system_msg = next((m["content"] for m in messages if m["role"] == "system"), None)
            user_msgs = [m for m in messages if m["role"] != "system"]
            kwargs = dict(
                model=cfg["model"],
                max_tokens=max_tokens,
                messages=user_msgs,
            )
            if system_msg:
                kwargs["system"] = system_msg
            async with client.messages.stream(**kwargs) as stream:
                async for text in stream.text_stream:
                    yield text

    async def _call_provider(
        self,
        provider: str,
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: int,
        json_mode: bool,
    ) -> str:
        cfg = PROVIDER_CONFIGS[provider]

        if cfg["client_type"] == "openai_compat":
            client = _get_openai_client(provider)
            kwargs: Dict[str, Any] = dict(
                model=cfg["model"],
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}
            resp = await client.chat.completions.create(**kwargs)
            return resp.choices[0].message.content

        elif cfg["client_type"] == "anthropic":
            client = anthropic.AsyncAnthropic(api_key=cfg["api_key"])
            system_msg = next((m["content"] for m in messages if m["role"] == "system"), None)
            user_msgs = [m for m in messages if m["role"] != "system"]
            kwargs = dict(
                model=cfg["model"],
                max_tokens=max_tokens,
                messages=user_msgs,
            )
            if system_msg:
                kwargs["system"] = system_msg
            resp = await client.messages.create(**kwargs)
            return resp.content[0].text

        raise ValueError(f"未知的client_type: {cfg['client_type']}")


# 全局单例
llm_gateway = LLMGateway()
