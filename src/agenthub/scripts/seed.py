"""Charge les donnees fictives du SI dans PostgreSQL. Lancable : python -m agenthub.scripts.seed"""

from __future__ import annotations

import psycopg
from psycopg.types.json import Jsonb

from agenthub.config import get_config, get_settings
from agenthub.db.schema import create_schema
from agenthub.logging_setup import configure_logging, get_logger
from agenthub.scripts import seed_data

log = get_logger("scripts.seed")


def seed(conn_str: str) -> None:
    """Remet a zero et insere les donnees fictives."""
    with psycopg.connect(conn_str, autocommit=True) as conn:
        conn.execute("TRUNCATE employees, orders, tickets, audit_log RESTART IDENTITY")
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO employees (id, nom, role, jours_conges_restants) "
                "VALUES (%s, %s, %s, %s)",
                [(e.id, e.nom, e.role, e.jours_conges_restants) for e in seed_data.employees()],
            )
            cur.executemany(
                "INSERT INTO orders (id, client, statut, date_commande, date_livraison_prevue) "
                "VALUES (%s, %s, %s, %s, %s)",
                [
                    (o.id, o.client, o.statut, o.date_commande, o.date_livraison_prevue)
                    for o in seed_data.orders()
                ],
            )
            cur.executemany(
                "INSERT INTO tickets (auteur, titre, description, priorite, statut, cree_le) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                [
                    (t.auteur, t.titre, t.description, t.priorite, t.statut, t.cree_le)
                    for t in seed_data.tickets()
                ],
            )
            cur.execute(
                "INSERT INTO audit_log (utilisateur, action, details) VALUES (%s, %s, %s)",
                ("systeme", "seed", Jsonb({"source": "seed_data"})),
            )


def main() -> int:
    configure_logging(get_settings().log_level)
    config = get_config()
    settings = get_settings()
    create_schema(settings.database_url, config.llm.embedding_dim)
    seed(settings.database_url)
    log.info(
        "seed_termine",
        employes=len(seed_data.employees()),
        commandes=len(seed_data.orders()),
        tickets=len(seed_data.tickets()),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
