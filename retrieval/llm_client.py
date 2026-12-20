"""
Multi-provider LLM client for retrieval and eval pipelines.

Configure via environment variables (see config.settings.LLMSettings):
  LLM_PROVIDER=groq       → groq/openai/gpt-oss-120b (default)
  LLM_PROVIDER=ollama     → ollama/qwen2.5:7b (local, requires Ollama running)
  LLM_PROVIDER=openai     → openai/gpt-4o-mini

  LLM_MODEL=<name>        → override the default model for the selected provider
  OLLAMA_BASE_URL=...     → default: http://localhost:11434

Usage:
    from retrieval.llm_client import LLMClient

    # Environment-driven (default):
    client = LLMClient()
    text = client.complete(messages=[{"role": "user", "content": "..."}])

    # Explicit model with a fallback chain (escalates a rung on any error):
    client = LLMClient(
        model_id="ollama/qwen3:8b",
        fallback_models=["groq/openai/gpt-oss-120b"],
    )

For ollama models, `api_base` is passed per call (never set globally on
litellm) so mixed-provider fallback chains do not poison each other.
"""

import logging
from collections.abc import Callable
from contextlib import nullcontext
from typing import Optional

import litellm

from config.settings import LLMSettings
from observability.langfuse import LangfuseTracer, get_langfuse_tracer, metadata_only

logger = logging.getLogger(__name__)

# Suppress litellm verbose output in notebooks
litellm.suppress_debug_info = True

_PROVIDER_DEFAULTS: dict[str, str] = {
    "groq": "openai/gpt-oss-120b",
    "ollama": "qwen2.5:7b",
    "openai": "gpt-4o-mini",
}


class LLMClient:
    """Multi-provider LLM client for retrieval and eval pipelines.

    Reads LLMSettings directly (not the cached get_settings()) so each
    construction reflects the current environment — the seam tests rely on.

    Note: with an explicit ``model_id``, ``provider`` is the text before the
    first "/"; for a model_id without a "/", provider == model_id (unvalidated).
    """

    def __init__(
        self,
        settings: Optional[LLMSettings] = None,
        tracer: Optional[LangfuseTracer] = None,
        model_id: Optional[str] = None,
        fallback_models: Optional[list[str]] = None,
    ) -> None:
        if model_id is None:
            settings = settings or LLMSettings()
            self.provider = settings.provider
            model = settings.model or _PROVIDER_DEFAULTS[self.provider]
            self.model_id = f"{self.provider}/{model}"
        else:
            # provider= is unused on this path; pinning a valid value keeps
            # ambient LLM_PROVIDER from poisoning env-independent explicit
            # chains (init kwargs beat env in pydantic-settings, while the
            # ollama_base_url env aliases still resolve).
            settings = settings or LLMSettings(provider="groq")
            self.model_id = model_id
            self.provider = model_id.split("/", 1)[0]
        self.fallback_models = list(fallback_models or [])
        if settings.groq_only:
            if self.provider != "groq":
                raise ValueError("Public deployment requires Groq models")
            self.fallback_models = [m for m in self.fallback_models if m.startswith("groq/")]
        self._ollama_base_url = settings.ollama_base_url
        self._api_keys = {
            provider: secret.get_secret_value()
            for provider, secret in (
                ("groq", settings.groq_api_key),
                ("openai", settings.openai_api_key),
            )
            if secret is not None
        }
        self._tracer = tracer or get_langfuse_tracer()

    def _api_base_for(self, model: str) -> Optional[str]:
        # api_base is per-call: a global litellm.api_base would poison the
        # non-ollama rungs of a mixed fallback chain.
        return self._ollama_base_url if model.startswith("ollama/") else None

    def _api_key_for(self, model: str) -> Optional[str]:
        # Per-call for the same reason as api_base. None lets litellm fall back to
        # its own environment lookup, which is how a deployed host supplies keys.
        return self._api_keys.get(model.split("/", 1)[0])

    def complete(
        self,
        messages: list[dict],
        temperature: float = 0.0,
        max_tokens: int = 200,
        *,
        on_token: Callable[[str], None] | None = None,
    ) -> str:
        """Try the next model only while no reply has been shown."""
        chain = [self.model_id, *self.fallback_models]
        with self._tracer.observe(
            name="llm.completion",
            as_type="generation",
            input=messages,
            metadata={"model_chain": chain},
        ) as observation:
            last_exc: Optional[Exception] = None
            for index, model in enumerate(chain):
                # Keep one billable generation. Child spans measure individual attempts.
                with (
                    self._tracer.observe(name="llm.attempt", metadata={"attempt": index + 1})
                    if metadata_only.get()
                    else nullcontext()
                ) as attempt:
                    if attempt:
                        attempt.update(model=model)
                    emitted = False
                    try:
                        response = litellm.completion(
                            model=model,
                            messages=messages,
                            temperature=temperature,
                            max_tokens=max_tokens,
                            api_base=self._api_base_for(model),
                            api_key=self._api_key_for(model),
                            **({"stream": True} if on_token else {}),
                        )
                        if on_token:
                            usage = None
                            parts = []
                            try:
                                for part in response:
                                    usage = getattr(part, "usage", None) or usage
                                    if not part.choices:
                                        continue
                                    token = part.choices[0].delta.content
                                    if token and (emitted or token.strip()):
                                        emitted = True
                                        parts.append(token)
                                        on_token(token)
                            finally:
                                close = getattr(response, "close", None)
                                if close:
                                    close()
                            content = "".join(parts)
                        else:
                            content = response.choices[0].message.content
                            usage = getattr(response, "usage", None)
                    except Exception as exc:
                        if attempt:
                            attempt.update(level="ERROR", metadata={"status": "provider_error"})
                        if emitted:
                            # A fallback would splice two different answers together.
                            observation.update(level="ERROR", status_message=str(exc))
                            raise
                        last_exc = exc
                        logger.warning(
                            "LLM %s failed (%s: %s); %s",
                            model,
                            type(exc).__name__,
                            exc,
                            "all rungs exhausted" if index == len(chain) - 1 else "escalating",
                        )
                        continue

                    if not content or not content.strip():
                        if attempt:
                            attempt.update(level="ERROR", metadata={"status": "empty_reply"})
                        # Realistic for reasoning models: thinking can burn the whole
                        # max_tokens budget and leave content None/empty.
                        last_exc = RuntimeError(f"{model} returned empty content")
                        logger.warning(
                            "LLM %s returned empty content; %s",
                            model,
                            "all rungs exhausted" if index == len(chain) - 1 else "escalating",
                        )
                        continue
                    text = content.strip()
                    usage_details = None
                    if usage is not None:
                        usage_details = {
                            key: value
                            for key, value in (
                                ("input", getattr(usage, "prompt_tokens", None)),
                                ("output", getattr(usage, "completion_tokens", None)),
                            )
                            if value is not None
                        }
                    observation.update(
                        output=text,
                        model=model,
                        model_parameters={"temperature": temperature, "max_tokens": max_tokens},
                        usage_details=usage_details or None,
                        metadata={"served_by": model, "escalations": index},
                    )
                    return text
            if last_exc is None:  # unreachable: chain always has >= 1 rung
                raise RuntimeError("model chain was empty")
            observation.update(
                level="ERROR",
                status_message=str(last_exc),
                metadata={"escalations": len(chain)},
            )
            raise last_exc

    def __repr__(self) -> str:
        return f"LLMClient(model={self.model_id!r})"


# Backwards-compatible alias — eval notebooks use this name
EvalLLMClient = LLMClient
