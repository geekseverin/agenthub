"""Fabrique du client modele selon le fournisseur configure et l'environnement."""

from __future__ import annotations

from agenthub.config import AppConfig, LLMConfig, Settings
from agenthub.llm.base import LLMClient
from agenthub.llm.fake import FakeLLMClient
from agenthub.logging_setup import get_logger

log = get_logger("llm.factory")


def build_real_client(api_key: str, llm_cfg: LLMConfig) -> LLMClient:
    """Instancie le client reel du fournisseur configure. Import tardif : le SDK
    d'un fournisseur non utilise n'est pas requis en mode factice."""
    if llm_cfg.provider == "openai":
        from agenthub.llm.openai_client import OpenAIClient

        return OpenAIClient(api_key, llm_cfg)
    from agenthub.llm.gemini import GeminiClient

    return GeminiClient(api_key, llm_cfg)


def build_llm(settings: Settings, config: AppConfig, *, cache: bool = False) -> LLMClient:
    """Construit le client modele : factice sans cle, reel sinon.

    `cache=True` enveloppe le client reel d'un cache disque (evaluations).
    """
    provider = config.llm.provider
    if settings.is_fake(provider):
        log.info("llm_mode", mode="fake", provider=provider)
        return FakeLLMClient(
            config.llm.generation_model, config.llm.embedding_model, config.llm.embedding_dim
        )

    client = build_real_client(settings.api_key_for(provider), config.llm)
    log.info("llm_mode", mode="real", provider=provider, model=config.llm.generation_model)
    if cache:
        from agenthub.llm.cache import CachingLLMClient

        return CachingLLMClient(client)
    return client
