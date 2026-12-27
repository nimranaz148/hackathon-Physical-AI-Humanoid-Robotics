"""Diagnostics: which Gemini chat models respond, and how fast (API-key protected)."""
import time

from fastapi import APIRouter, Depends
from openai import OpenAI

from src.api.security import get_api_key
from src.core.config import settings
from src.core.models import _available_models, _chat_candidates, chat_models

router = APIRouter()


@router.get("/diag/models", dependencies=[Depends(get_api_key)])
def diag_models(effort: str = "", model: str = ""):
    client = OpenAI(api_key=settings.GEMINI_API_KEY, base_url=settings.GEMINI_BASE_URL, max_retries=0, timeout=40)
    results = []
    models = [model] if model else _chat_candidates(_available_models())[:6]
    for model in models:
        start = time.time()
        try:
            extra = {"reasoning_effort": effort} if effort else {}
            r = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": "In one sentence, what is ROS 2?"}],
                max_tokens=200,
                **extra,
            )
            results.append({"model": model, "ok": True, "seconds": round(time.time() - start, 1),
                            "reply": (r.choices[0].message.content or "")[:80]})
        except Exception as e:
            results.append({"model": model, "ok": False, "seconds": round(time.time() - start, 1), "error": str(e)[:160]})
    return {"fallback_order": chat_models(), "effort": effort or None, "results": results}
