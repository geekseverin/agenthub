"""Liste les modeles reels disponibles avec la cle. python -m agenthub.scripts.list_models"""

from __future__ import annotations

import sys

from agenthub.config import get_config, get_settings
from agenthub.llm.factory import build_real_client
from agenthub.logging_setup import configure_logging, get_logger

log = get_logger("scripts.models")

_ENV_VAR = {"gemini": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY"}


def main() -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    config = get_config()
    provider = config.llm.provider
    if settings.is_fake(provider):
        var = _ENV_VAR[provider]
        print(f"Aucune cle {provider} detectee. Definissez {var} pour lister les modeles reels.")
        return 1

    client = build_real_client(settings.api_key_for(provider), config.llm)
    try:
        noms = client.list_models()
    except Exception as exc:
        print(f"Erreur lors de la liste des modeles : {exc}", file=sys.stderr)
        return 1
    print(f"Modeles disponibles ({provider}) :")
    for nom in sorted(noms):
        print(f"  - {nom}")
    print(
        f"\nConfiguration actuelle : fournisseur={provider}, "
        f"generation={config.llm.generation_model}, "
        f"embeddings={config.llm.embedding_model} (dim {config.llm.embedding_dim}), "
        f"juge={config.llm.judge_model}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
