"""Liste les modeles Gemini reels disponibles avec la cle. python -m agenthub.scripts.list_models"""

from __future__ import annotations

import sys

from agenthub.config import get_config, get_settings
from agenthub.logging_setup import configure_logging, get_logger

log = get_logger("scripts.models")


def main() -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    if settings.use_fake_llm:
        print(
            "Aucune cle Gemini detectee. Definissez GEMINI_API_KEY pour lister les modeles reels."
        )
        return 1
    config = get_config()
    from agenthub.llm.gemini import GeminiClient

    client = GeminiClient(settings.gemini_api_key, config.llm)
    try:
        noms = client.list_models()
    except Exception as exc:
        print(f"Erreur lors de la liste des modeles : {exc}", file=sys.stderr)
        return 1
    print("Modeles disponibles :")
    for nom in sorted(noms):
        print(f"  - {nom}")
    print(
        f"\nConfiguration actuelle : generation={config.llm.generation_model}, "
        f"embeddings={config.llm.embedding_model} (dim {config.llm.embedding_dim}), "
        f"juge={config.llm.judge_model}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
