"""Client OpenAI reel via le SDK openai, avec reprise et comptabilite des couts."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any, TypeVar

from openai import (
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    OpenAI,
    RateLimitError,
)
from pydantic import BaseModel
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from agenthub.config import LLMConfig
from agenthub.domain import Usage
from agenthub.llm.base import LLMClient, LLMError, LLMResult
from agenthub.llm.cost import make_usage
from agenthub.logging_setup import get_logger

log = get_logger("llm.openai")

_T = TypeVar("_T")

# Erreurs transitoires : limite de debit, service indisponible, reseau.
_RETRYABLE = (RateLimitError, InternalServerError, APIConnectionError, APITimeoutError)


class OpenAIError(LLMError):
    """Erreur claire remontee a l'appelant quand le modele OpenAI echoue."""


class OpenAIClient(LLMClient):
    """Client modele reel. Toutes les erreurs deviennent des OpenAIError explicites."""

    def __init__(self, api_key: str, cfg: LLMConfig) -> None:
        if not api_key:
            raise OpenAIError("cle OpenAI absente : impossible d'utiliser le modele reel")
        self._cfg = cfg
        self._client = OpenAI(api_key=api_key, timeout=cfg.request_timeout_s)
        self.generation_model = cfg.generation_model
        self.embedding_model = cfg.embedding_model
        self.embedding_dim = cfg.embedding_dim

    def _retry(self) -> Callable[[Callable[[], _T]], Callable[[], _T]]:
        return retry(
            retry=retry_if_exception_type(_RETRYABLE),
            wait=wait_exponential(
                multiplier=self._cfg.retry.initial_wait_s, max=self._cfg.retry.max_wait_s
            ),
            stop=stop_after_attempt(self._cfg.retry.max_attempts),
            reraise=True,
        )

    def _messages(self, system: str, user: str) -> Any:
        # Type large cote appelant : les TypedDict precis du SDK sont verifies par
        # OpenAI a l'appel, et un dict simple est accepte en pratique.
        return [{"role": "system", "content": system}, {"role": "user", "content": user}]

    def _usage_from(self, usage: object) -> Usage:
        p = int(getattr(usage, "prompt_tokens", 0) or 0)
        o = int(getattr(usage, "completion_tokens", 0) or 0)
        return make_usage(
            p, o, self._cfg.price_input_eur_per_mtok, self._cfg.price_output_eur_per_mtok
        )

    def generate(self, system: str, user: str, *, temperature: float | None = None) -> LLMResult:
        @self._retry()
        def _call():  # type: ignore[no-untyped-def]
            return self._client.chat.completions.create(
                model=self.generation_model,
                messages=self._messages(system, user),
                temperature=self._cfg.temperature if temperature is None else temperature,
                max_completion_tokens=self._cfg.max_output_tokens,
            )

        try:
            resp = _call()
        except Exception as exc:
            log.error("openai_generate_failed", error=str(exc))
            raise OpenAIError("le modele n'a pas pu generer de reponse") from exc
        text = resp.choices[0].message.content or ""
        return LLMResult(text=text, usage=self._usage_from(resp.usage))

    def stream(
        self, system: str, user: str, usage: Usage, *, temperature: float | None = None
    ) -> Iterator[str]:
        @self._retry()
        def _open():  # type: ignore[no-untyped-def]
            return self._client.chat.completions.create(
                model=self.generation_model,
                messages=self._messages(system, user),
                temperature=self._cfg.temperature if temperature is None else temperature,
                max_completion_tokens=self._cfg.max_output_tokens,
                stream=True,
                stream_options={"include_usage": True},
            )

        try:
            for chunk in _open():
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
                if chunk.usage is not None:
                    usage.add(self._usage_from(chunk.usage))
        except Exception as exc:
            log.error("openai_stream_failed", error=str(exc))
            raise OpenAIError("le modele n'a pas pu generer de reponse") from exc

    def generate_structured(
        self, system: str, user: str, schema: type[BaseModel]
    ) -> tuple[BaseModel, Usage]:
        @self._retry()
        def _call():  # type: ignore[no-untyped-def]
            return self._client.chat.completions.parse(
                model=self.generation_model,
                messages=self._messages(system, user),
                temperature=0,
                response_format=schema,
            )

        try:
            resp = _call()
        except Exception as exc:
            log.error("openai_structured_failed", error=str(exc))
            raise OpenAIError("le modele n'a pas pu produire de sortie structuree") from exc
        parsed = resp.choices[0].message.parsed
        if parsed is None:
            raise OpenAIError("le modele n'a pas produit de sortie structuree valide")
        return parsed, self._usage_from(resp.usage)

    def embed(self, texts: list[str]) -> list[list[float]]:
        @self._retry()
        def _call():  # type: ignore[no-untyped-def]
            return self._client.embeddings.create(
                model=self.embedding_model, input=texts, dimensions=self.embedding_dim
            )

        try:
            resp = _call()
        except Exception as exc:
            log.error("openai_embed_failed", error=str(exc))
            raise OpenAIError("le modele n'a pas pu calculer les embeddings") from exc
        vectors = [list(e.embedding) for e in resp.data]
        for v in vectors:
            if len(v) != self.embedding_dim:
                raise OpenAIError(
                    f"dimension d'embedding {len(v)} differente de la configuration "
                    f"{self.embedding_dim} : ajustez llm.embedding_dim"
                )
        return vectors

    def list_models(self) -> list[str]:
        try:
            return [m.id for m in self._client.models.list()]
        except Exception as exc:
            raise OpenAIError("impossible de lister les modeles") from exc
