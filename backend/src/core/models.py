"""Pick Gemini model names that actually exist for this API key.

Google retires Gemini models regularly; a hard-coded name then fails with a 404.
At first use we list the available models (OpenAI-compatible endpoint) and, if
the configured name is missing, fall back to the best available match.
"""
from functools import lru_cache
from typing import List

from openai import OpenAI

from src.core.config import settings

# Never pick these (other modalities / small variants)
_NEVER = ("image", "tts", "audio", "live", "vision", "embedding", "learnlm", "gemma", "8b", "robotics", "computer-use")
# Prefer stable models; accept these only if nothing stable exists
_UNSTABLE = ("exp", "preview", "thinking", "lite")


@lru_cache(maxsize=1)
def _available_models() -> List[str]:
    try:
        client = OpenAI(api_key=settings.GEMINI_API_KEY, base_url=settings.GEMINI_BASE_URL)
        ids = [m.id.split("/")[-1] for m in client.models.list()]
        print(f"Gemini models available: {len(ids)}")
        return ids
    except Exception as e:
        print(f"Could not list Gemini models ({e}); using configured names as-is")
        return []


def _version_key(name: str):
    # "gemini-3.0-flash" -> (3, 0); unknown versions sort first
    parts = name.split("-")
    try:
        return tuple(int(x) for x in parts[1].split("."))
    except (IndexError, ValueError):
        return (0,)


def _chat_candidates(available: List[str]) -> List[str]:
    """Available chat models, best first: stable flash, stable pro, then unstable ones."""
    usable = [m for m in available if m.startswith("gemini-") and not any(w in m for w in _NEVER)]
    stable = [m for m in usable if not any(w in m for w in _UNSTABLE)]
    unstable = [m for m in usable if m not in stable]
    ordered: List[str] = []
    for pool in (stable, unstable):
        for family in ("flash", "pro"):
            ordered += sorted((m for m in pool if family in m), key=_version_key, reverse=True)
    return ordered


@lru_cache(maxsize=1)
def chat_model() -> str:
    """Preferred model if listed, else the best available candidate.

    Not probed with a test request (that spends the small free-tier quota);
    the agent falls back to the next model at request time instead.
    """
    preferred = settings.CHAT_MODEL
    available = _available_models()
    if not available or preferred in available:
        return preferred
    candidates = _chat_candidates(available)
    chosen = candidates[0] if candidates else preferred
    print(f"Chat model {preferred!r} not listed; using {chosen!r}")
    return chosen


@lru_cache(maxsize=1)
def embedding_model() -> str:
    preferred = settings.EMBEDDING_MODEL
    available = _available_models()
    if not available or preferred in available:
        return preferred
    candidates = [m for m in available if "embedding" in m]
    if not candidates:
        return preferred
    chosen = next((m for m in candidates if m.startswith("gemini-embedding")), candidates[0])
    print(f"Embedding model '{preferred}' not available; using '{chosen}'")
    return chosen


@lru_cache(maxsize=1)
def chat_models() -> List[str]:
    """Working chat model first, then other candidates to fall back to (overload/quota)."""
    first = chat_model()
    others = [m for m in _chat_candidates(_available_models()) if m != first]
    return [first] + others[:4]


def fallback_configured() -> bool:
    return bool(settings.FALLBACK_API_KEY and settings.FALLBACK_BASE_URL)


# Preferred fallback models (substring match, best first) and models never to use
_FALLBACK_PREFER = ("gpt-oss-120b", "llama-4", "llama-3.3-70b", "kimi", "qwen", "deepseek", "llama", "gpt-oss")
_FALLBACK_NEVER = ("guard", "whisper", "tts", "embed", "distil", "compound", "vision", "audio", "safety", "prompt")


@lru_cache(maxsize=1)
def fallback_model() -> str:
    """Configured fallback model if the provider has it, else the best one it lists."""
    preferred = settings.FALLBACK_MODEL
    try:
        client = OpenAI(api_key=settings.FALLBACK_API_KEY, base_url=settings.FALLBACK_BASE_URL)
        ids = [m.id for m in client.models.list()]
    except Exception as e:
        print(f"Could not list fallback models ({e}); using {preferred!r}")
        return preferred
    if preferred and preferred in ids:
        return preferred
    usable = [m for m in ids if not any(w in m.lower() for w in _FALLBACK_NEVER)]
    for want in _FALLBACK_PREFER:
        match = sorted(m for m in usable if want in m.lower())
        if match:
            print(f"Fallback model {preferred!r} not available; using {match[-1]!r}")
            return match[-1]
    chosen = usable[0] if usable else preferred
    print(f"Fallback model {preferred!r} not available; using {chosen!r}")
    return chosen


def llm_targets() -> List[dict]:
    """Every model to try, in order: Gemini models first, then the fallback provider."""
    effort = {"reasoning_effort": settings.REASONING_EFFORT} if settings.REASONING_EFFORT else {}
    targets = [
        {"provider": "gemini", "model": m, "api_key": settings.GEMINI_API_KEY,
         "base_url": settings.GEMINI_BASE_URL, "extra": effort}
        for m in chat_models()
    ]
    if fallback_configured():
        targets.append({"provider": settings.FALLBACK_PROVIDER, "model": fallback_model(),
                        "api_key": settings.FALLBACK_API_KEY, "base_url": settings.FALLBACK_BASE_URL,
                        "extra": {}})
    return targets


def is_retryable(error: Exception) -> bool:
    """Quota, overload, missing model or timeout: worth trying the next model."""
    status = getattr(error, "status_code", None)
    return status in (404, 429, 500, 502, 503) or "timeout" in type(error).__name__.lower()
