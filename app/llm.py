"""Single wrapper around Google Gemini (free tier) with retry on 429 rate limits."""

import time

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from app import config

_llm: ChatGoogleGenerativeAI | None = None


def get_llm() -> ChatGoogleGenerativeAI:
    """Return a cached Gemini chat model configured at temperature 0."""
    global _llm
    if _llm is None:
        if not config.GOOGLE_API_KEY:
            raise RuntimeError("GOOGLE_API_KEY is not set in .env or environment variables.")
        _llm = ChatGoogleGenerativeAI(
            model=config.GEMINI_MODEL,
            api_key=config.GOOGLE_API_KEY,
            temperature=0,
        )
    return _llm


def _extract_text(content) -> str:
    """Normalize LangChain message content (string or content-block list) to plain text."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
        return "\n".join(parts).strip()
    return str(content).strip()


def _is_rate_limit_error(exc: Exception) -> bool:
    """Detect HTTP 429 / RESOURCE_EXHAUSTED errors from the Gemini API."""
    msg = str(exc).lower()
    return "429" in msg or "resource_exhausted" in msg or "rate limit" in msg or "quota" in msg


def call_llm(system_prompt: str, user_prompt: str, max_retries: int = 4) -> str:
    """Call Gemini with exponential backoff retries on 429 rate-limit responses."""
    llm = get_llm()
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ]

    delay_seconds = 5.0
    for attempt in range(max_retries + 1):
        try:
            response = llm.invoke(messages)
            return _extract_text(response.content)
        except Exception as exc:
            if _is_rate_limit_error(exc) and attempt < max_retries:
                time.sleep(delay_seconds)
                delay_seconds = min(delay_seconds * 2, 45.0)
                continue
            raise
