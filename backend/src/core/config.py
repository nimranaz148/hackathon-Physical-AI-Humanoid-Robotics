from dotenv import load_dotenv
import os

load_dotenv()

class Settings:
    def __init__(self):
        self.GEMINI_API_KEY: str = self._get_required_env("GEMINI_API_KEY")
        # Qdrant Cloud is optional. Without QDRANT_URL the backend uses Qdrant's
        # local mode (no server/account) and ingests the docs on startup.
        self.QDRANT_URL: str = os.getenv("QDRANT_URL", "")
        self.QDRANT_API_KEY: str = os.getenv("QDRANT_API_KEY", "")
        self.QDRANT_LOCAL_PATH: str = os.getenv("QDRANT_LOCAL_PATH", "qdrant_data")
        # Optional: without it the chat works, but sign-up/sign-in and chat logging are off
        self.NEON_DB_URL: str = os.getenv("NEON_DB_URL", "")
        self.API_KEY: str = self._get_required_env("API_KEY")
        # Gemini OpenAI-compatible endpoint
        self.GEMINI_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
        # Model names are configurable because Google retires older Gemini models.
        self.CHAT_MODEL: str = os.getenv("CHAT_MODEL", "gemini-2.5-flash")
        self.EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
        # Gemini 3 models "think" before answering (30-40s by default). "low" keeps
        # answers fast; set "" to use the model default.
        self.REASONING_EFFORT: str = os.getenv("REASONING_EFFORT", "low")
        # Optional second LLM provider (any OpenAI-compatible API), used when every
        # Gemini model fails (quota 429 / overload 503). FALLBACK_PROVIDER picks
        # defaults for the URL and model; FALLBACK_BASE_URL / FALLBACK_MODEL override.
        provider = os.getenv("FALLBACK_PROVIDER", "groq").strip().lower()
        presets = {
            "groq": ("https://api.groq.com/openai/v1", "llama-3.3-70b-versatile"),
            "deepseek": ("https://api.deepseek.com", "deepseek-chat"),
            "openrouter": ("https://openrouter.ai/api/v1", "meta-llama/llama-3.3-70b-instruct:free"),
            "opencode": ("https://opencode.ai/zen/v1", ""),
        }
        default_url, default_model = presets.get(provider, ("", ""))
        self.FALLBACK_PROVIDER: str = provider
        self.FALLBACK_API_KEY: str = os.getenv("FALLBACK_API_KEY", "")
        self.FALLBACK_BASE_URL: str = os.getenv("FALLBACK_BASE_URL", default_url)
        self.FALLBACK_MODEL: str = os.getenv("FALLBACK_MODEL", default_model)
        # Optional: absolute path to the textbook markdown docs used by /api/ingest
        self.DOCS_PATH: str = os.getenv("DOCS_PATH", "")

    def _get_required_env(self, key: str) -> str:
        value = os.getenv(key)
        if not value:
            raise ValueError(f"Required environment variable '{key}' is not set.")
        return value

settings = Settings()
