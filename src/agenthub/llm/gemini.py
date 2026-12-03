"""Client Gemini reel via le SDK google-genai, avec reprise et comptabilite des couts."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any, TypeVar, cast

from google import genai
from google.genai import types
from pydantic import BaseModel
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from agenthub.config import LLMConfig
from agenthub.domain import Usage
from agenthub.llm.base import LLMClient, LLMError, LLMResult
from agenthub.llm.cost import make_usage
from agenthub.logging_setup import get_logger

log = get_logger("llm.gemini")

_T = TypeVar("_T")

# Codes HTTP transitoires : quota depasse, service surcharge, erreurs serveur.
_RETRYABLE_CODES = {429, 500, 502, 503, 504}


def _is_retryable(exc: BaseException) -> bool:
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if isinstance(code, int) and code in _RETRYABLE_CODES:
        return True
    name = type(exc).__name__
    return name in {"ServerError", "APIError"} and "ClientError" not in name


class GeminiError(LLMError):
    """Erreur claire remontee a l'appelant quand le modele Gemini echoue."""


class GeminiClient(LLMClient):
    """Client modele reel. Toutes les erreurs deviennent des GeminiError explicites."""

    def __init__(self, api_key: str, cfg: LLMConfig) -> None:
        if not api_key:
            raise GeminiError("cle Gemini absente : impossible d'utiliser le modele reel")
        self._cfg = cfg
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=cfg.request_timeout_s * 1000),
        )
        self.generation_model = cfg.generation_model
        self.embedding_model = cfg.embedding_model
        self.embedding_dim = cfg.embedding_dim

    def _retry(self) -> Callable[[Callable[[], _T]], Callable[[], _T]]:
        return retry(
            retry=retry_if_exception(_is_retryable),
            wait=wait_exponential(
                multiplier=self._cfg.retry.initial_wait_s, max=self._cfg.retry.max_wait_s
            ),
            stop=stop_after_attempt(self._cfg.retry.max_attempts),
            reraise=True,
        )

    def _gen_config(self, temperature: float | None) -> types.GenerateContentConfig:
        return types.GenerateContentConfig(
            temperature=self._cfg.temperature if temperature is None else temperature,
            max_output_tokens=self._cfg.max_output_tokens,
        )

    def _usage_from(self, meta: object) -> Usage:
        p = int(getattr(meta, "prompt_token_count", 0) or 0)
        o = int(getattr(meta, "candidates_token_count", 0) or 0)
        return make_usage(
            p, o, self._cfg.price_input_eur_per_mtok, self._cfg.price_output_eur_per_mtok
        )

    def generate(self, system: str, user: str, *, temperature: float | None = None) -> LLMResult:
        config = self._gen_config(temperature)
        config.system_instruction = system

        @self._retry()
        def _call() -> types.GenerateContentResponse:
            return self._client.models.generate_content(
                model=self.generation_model, contents=user, config=config
            )

        try:
            resp = _call()
        except Exception as exc:
            log.error("gemini_generate_failed", error=str(exc))
            raise GeminiError("le modele n'a pas pu generer de reponse") from exc
        return LLMResult(text=resp.text or "", usage=self._usage_from(resp.usage_metadata))

    def stream(
        self, system: str, user: str, usage: Usage, *, temperature: float | None = None
    ) -> Iterator[str]:
        config = self._gen_config(temperature)
        config.system_instruction = system

        @self._retry()
        def _open():  # type: ignore[no-untyped-def]
            return self._client.models.generate_content_stream(
                model=self.generation_model, contents=user, config=config
            )

        try:
            last_meta: object | None = None
            for chunk in _open():
                if chunk.text:
                    yield chunk.text
                if getattr(chunk, "usage_metadata", None) is not None:
                    last_meta = chunk.usage_metadata
            if last_meta is not None:
                usage.add(self._usage_from(last_meta))
        except Exception as exc:
            log.error("gemini_stream_failed", error=str(exc))
            raise GeminiError("le modele n'a pas pu generer de reponse") from exc

    def generate_structured(
        self, system: str, user: str, schema: type[BaseModel]
    ) -> tuple[BaseModel, Usage]:
        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=0.0,
            response_mime_type="application/json",
            response_schema=schema,
        )

        @self._retry()
        def _call() -> types.GenerateContentResponse:
            return self._client.models.generate_content(
                model=self.generation_model, contents=user, config=config
            )

        try:
            resp = _call()
        except Exception as exc:
            log.error("gemini_structured_failed", error=str(exc))
            raise GeminiError("le modele n'a pas pu produire de sortie structuree") from exc
        parsed = resp.parsed
        obj = (
            parsed if isinstance(parsed, schema) else schema.model_validate_json(resp.text or "{}")
        )
        return obj, self._usage_from(resp.usage_metadata)

    def embed(self, texts: list[str]) -> list[list[float]]:
        config = types.EmbedContentConfig(
            output_dimensionality=self.embedding_dim, task_type="RETRIEVAL_DOCUMENT"
        )

        @self._retry()
        def _call() -> types.EmbedContentResponse:
            return self._client.models.embed_content(
                model=self.embedding_model, contents=cast(Any, texts), config=config
            )

        try:
            resp = _call()
        except Exception as exc:
            log.error("gemini_embed_failed", error=str(exc))
            raise GeminiError("le modele n'a pas pu calculer les embeddings") from exc
        vectors = [list(e.values or []) for e in (resp.embeddings or [])]
        for v in vectors:
            if len(v) != self.embedding_dim:
                raise GeminiError(
                    f"dimension d'embedding {len(v)} differente de la configuration "
                    f"{self.embedding_dim} : ajustez llm.embedding_dim"
                )
        return vectors

    def list_models(self) -> list[str]:
        try:
            return [m.name or "" for m in self._client.models.list()]
        except Exception as exc:
            raise GeminiError("impossible de lister les modeles") from exc
