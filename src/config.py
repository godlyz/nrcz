from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field
from langchain_openai import ChatOpenAI


def _load_env() -> None:
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if env_path.exists():
        load_dotenv(env_path)


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


class Settings(BaseModel):
    deepseek_base_url: str = Field(default="https://api.deepseek.com")
    deepseek_api_key: str = Field(default="")
    deepseek_model_name: str = Field(default="deepseek-chat")
    tavily_api_key: Optional[str] = Field(default=None)
    checkpoint_sqlite_path: Optional[str] = Field(default=None)
    checkpoint_mode: str = Field(default="memory")
    memory_mode: Optional[str] = Field(default=None)
    summary_trigger_count: int = Field(default=6)
    summary_keep_last: int = Field(default=2)
    use_subgraph: bool = Field(default=False)
    dynamic_breakpoint_enabled: bool = Field(default=False)
    dynamic_breakpoint_request_max_len: int = Field(default=120)


def load_settings() -> Settings:
    _load_env()
    return Settings(
        deepseek_base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        deepseek_api_key=os.getenv("DEEPSEEK_API_KEY", ""),
        deepseek_model_name=os.getenv("DEEPSEEK_MODEL_NAME", "deepseek-chat"),
        tavily_api_key=os.getenv("TAVILY_API_KEY"),
        checkpoint_sqlite_path=os.getenv("CHECKPOINT_SQLITE_PATH"),
        checkpoint_mode=os.getenv("CHECKPOINT_MODE", "memory"),
        memory_mode=os.getenv("MEMORY_MODE"),
        summary_trigger_count=int(os.getenv("SUMMARY_TRIGGER_COUNT", "6")),
        summary_keep_last=int(os.getenv("SUMMARY_KEEP_LAST", "2")),
        use_subgraph=_parse_bool(os.getenv("USE_SUBGRAPH"), False),
        dynamic_breakpoint_enabled=_parse_bool(
            os.getenv("DYNAMIC_BREAKPOINT_ENABLED"), False
        ),
        dynamic_breakpoint_request_max_len=int(
            os.getenv("DYNAMIC_BREAKPOINT_REQUEST_MAX_LEN", "120")
        ),
    )


def create_llm(settings: Settings) -> ChatOpenAI:
    if not settings.deepseek_api_key:
        raise RuntimeError("DEEPSEEK_API_KEY 未配置，请在 .env 中设置。")
    return ChatOpenAI(
        model=settings.deepseek_model_name,
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        temperature=0.7,
    )


def normalize_checkpoint_mode(mode: str) -> str:
    value = (mode or "").strip().lower()
    mapping = {
        "short": "memory",
        "short-term": "memory",
        "short_term": "memory",
        "memory": "memory",
        "long": "sqlite",
        "long-term": "sqlite",
        "long_term": "sqlite",
        "sqlite": "sqlite",
        "hybrid": "hybrid",
    }
    return mapping.get(value, value or "memory")
