"""Fabrique du client modele selon l'environnement."""

from __future__ import annotations

from agenthub.config import AppConfig, Settings
from agenthub.llm.base import LLMClient
from agenthub.llm.fake import FakeLLMClient
from agenthub.logging_setup import get_logger

log = get_logger("llm.factory")


def build_llm(settings: Settings, config: AppConfig, *, cache: bool = False) -> LLMClient:
    """Construit le client modele : factice sans cle, reel sinon.

    `cache=True` enveloppe le client reel d'un cache disque (evaluations).
    """
    if settings.use_fake_llm:
        log.info("llm_mode", mode="fake")
        return FakeLLMClient(
            config.llm.generation_model, config.llm.embedding_model, config.llm.embedding_dim
        )

    from agenthub.llm.gemini import GeminiClient  # import tardif : SDK non requis en mode factice

    client: LLMClient = GeminiClient(settings.gemini_api_key, config.llm)
    log.info("llm_mode", mode="real", model=config.llm.generation_model)
    if cache:
        from agenthub.llm.cache import CachingLLMClient

        return CachingLLMClient(client)
    return client
