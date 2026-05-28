"""
LLM多模型网关
支持：DeepSeek (主力) / Claude (备用) / 火山引擎 (预留) / OpenAI GPT (预留)
特性：自动降级、流式输出、Token统计
"""
import time
import asyncio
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


# 持久化客户端连接池缓存以加速 API 调用建立
_CLIENT_CACHE: Dict[str, AsyncOpenAI] = {}
_ANTHROPIC_CLIENT_CACHE: Dict[str, anthropic.AsyncAnthropic] = {}


def _get_openai_client(provider_or_cfg: Any) -> AsyncOpenAI:
    if isinstance(provider_or_cfg, str):
        cfg = PROVIDER_CONFIGS[provider_or_cfg]
    else:
        cfg = provider_or_cfg
    
    # 结合 API key 与 base URL 组成缓存键名
    cache_key = f"{cfg.get('api_key')}_{cfg.get('base_url')}"
    if cache_key not in _CLIENT_CACHE:
        _CLIENT_CACHE[cache_key] = AsyncOpenAI(
            api_key=cfg["api_key"], 
            base_url=cfg["base_url"],
            timeout=20.0
        )
    return _CLIENT_CACHE[cache_key]



def _get_active_providers(preferred: str) -> List[str]:
    """返回按优先级排序的可用提供商列表，preferred排第一"""
    active = [p for p, c in PROVIDER_CONFIGS.items() if c["enabled"]]
    active.sort(key=lambda p: (p != preferred, PROVIDER_CONFIGS[p]["priority"]))
    return active


class LLMGateway:
    """统一LLM调用网关"""

    def __init__(self):
        self._cache_providers: Optional[Dict[str, Dict]] = None
        self._cache_time: float = 0.0
        self._lock: Optional[asyncio.Lock] = None

    async def _load_providers_from_db(self) -> Dict[str, Dict]:
        """从数据库动态加载 LLM 提供商配置，若失败或为空则使用 settings 静态兜底"""
        try:
            from app.core.database import AsyncSessionLocal
            from app.models.models import LLMProvider
            from sqlalchemy import select
            
            async with AsyncSessionLocal() as db:
                result = await db.execute(select(LLMProvider))
                db_providers = result.scalars().all()
                
                if not db_providers:
                    logger.warning("[LLMGateway] 数据库中未找到 LLM 提供商记录，将回落至本地静态配置")
                    return PROVIDER_CONFIGS
                
                dynamic_configs = {}
                for p in db_providers:
                    p_name_lower = p.name.lower()
                    # 映射客户端类型
                    client_type = "anthropic" if p_name_lower == "claude" else "openai_compat"
                    dynamic_configs[p_name_lower] = {
                        "api_key": p.api_key or "",
                        "base_url": p.base_url or "",
                        "model": p.default_model or "",
                        "priority": p.priority,
                        "enabled": p.enabled and bool(p.api_key),
                        "client_type": client_type,
                    }
                return dynamic_configs
        except Exception as e:
            logger.warning(f"[LLMGateway] 从数据库加载 LLM 提供商配置失败: {e}，回落至静态配置")
            return PROVIDER_CONFIGS

    async def _get_active_providers_list(self, preferred: str) -> List[Dict[str, Any]]:
        """获取处于启用状态且按优先级排序的提供商列表，首选 provider 排在第一位"""
        now = time.time()
        # 30秒 TTL 缓存
        if self._cache_providers is None or (now - self._cache_time > 30):
            self._cache_providers = await self._load_providers_from_db()
            self._cache_time = now
        
        configs = self._cache_providers
        active = []
        for name, cfg in configs.items():
            if cfg["enabled"]:
                cfg_copy = cfg.copy()
                cfg_copy["name"] = name
                active.append(cfg_copy)
        
        # 排序：首选 preferred 且 enabled 的排在最前面，其余按 priority 排序
        preferred_lower = preferred.lower() if preferred else ""
        active.sort(key=lambda x: (x["name"] != preferred_lower, x["priority"]))
        return active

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
        providers = await self._get_active_providers_list(preferred)

        if not providers:
            raise RuntimeError("没有可用的LLM提供商，请检查API Key配置")

        last_error = None
        for cfg in providers:
            p_name = cfg["name"]
            try:
                logger.info(f"[LLMGateway] 使用提供商: {p_name}")
                return await self._call_provider(cfg, messages, temperature, max_tokens, json_mode)
            except Exception as e:
                logger.warning(f"[LLMGateway] {p_name} 调用失败: {e}，尝试下一个...")
                last_error = e

        raise RuntimeError(f"所有LLM提供商均失败，最后错误: {last_error}")

    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        provider: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> AsyncIterator[str]:
        """流式输出，返回文本delta片段的异步生成器，支持多提供商自动降级"""
        preferred = provider or settings.default_llm_provider
        providers = await self._get_active_providers_list(preferred)

        if not providers:
            raise RuntimeError("没有可用的LLM提供商")

        last_error = None
        yielded_any = False
        
        for cfg in providers:
            p_name = cfg["name"]
            try:
                logger.info(f"[LLMGateway] 尝试流式调用提供商: {p_name}")
                if cfg["client_type"] == "openai_compat":
                    client = _get_openai_client(cfg)
                    extra = {}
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
                            yielded_any = True
                            yield delta
                    break

                elif cfg["client_type"] == "anthropic":
                    cache_key = f"{cfg['api_key']}_{cfg.get('base_url', '')}"
                    if cache_key not in _ANTHROPIC_CLIENT_CACHE:
                        kwargs_anthropic = dict(
                            api_key=cfg["api_key"],
                            timeout=20.0,
                        )
                        if cfg.get("base_url"):
                            kwargs_anthropic["base_url"] = cfg["base_url"]
                        _ANTHROPIC_CLIENT_CACHE[cache_key] = anthropic.AsyncAnthropic(**kwargs_anthropic)
                    client = _ANTHROPIC_CLIENT_CACHE[cache_key]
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
                            yielded_any = True
                            yield text
                    break
            except Exception as e:
                if yielded_any:
                    logger.error(f"[LLMGateway] 流式调用 {p_name} 传输中途出错: {e}")
                    raise e
                logger.warning(f"[LLMGateway] 流式调用 {p_name} 启动失败: {e}，尝试下一个提供商...")
                last_error = e
                continue
        else:
            raise RuntimeError(f"所有LLM提供商流式调用均失败，最后错误: {last_error}")

    async def _call_provider(
        self,
        cfg: Dict[str, Any],
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: int,
        json_mode: bool,
    ) -> str:
        if cfg["client_type"] == "openai_compat":
            client = _get_openai_client(cfg)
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
            cache_key = f"{cfg['api_key']}_{cfg.get('base_url', '')}"
            if cache_key not in _ANTHROPIC_CLIENT_CACHE:
                kwargs_anthropic = dict(
                    api_key=cfg["api_key"],
                    timeout=20.0,
                )
                if cfg.get("base_url"):
                    kwargs_anthropic["base_url"] = cfg["base_url"]
                _ANTHROPIC_CLIENT_CACHE[cache_key] = anthropic.AsyncAnthropic(**kwargs_anthropic)
            client = _ANTHROPIC_CLIENT_CACHE[cache_key]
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
