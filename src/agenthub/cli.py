"""Interface en ligne de commande d'AgentHub."""

from __future__ import annotations

import argparse


def main() -> int:
    parser = argparse.ArgumentParser(prog="agenthub", description="Hub d'assistants IA.")
    sub = parser.add_subparsers(dest="commande", required=True)
    sub.add_parser("serve", help="Lance l'API et l'interface")
    sub.add_parser("seed", help="Charge les donnees fictives")
    sub.add_parser("index", help="Indexe les documents")
    sub.add_parser("models", help="Liste les modeles Gemini disponibles")
    args = parser.parse_args()

    if args.commande == "serve":
        import uvicorn

        uvicorn.run("agenthub.main:app", host="0.0.0.0", port=8000)
        return 0
    if args.commande == "seed":
        from agenthub.scripts.seed import main as seed_main

        return seed_main()
    if args.commande == "index":
        from agenthub.scripts.index import main as index_main

        return index_main()
    if args.commande == "models":
        from agenthub.scripts.list_models import main as models_main

        return models_main()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
