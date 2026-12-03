"""Creation du schema PostgreSQL (tables SI et magasin vectoriel)."""

from __future__ import annotations

import psycopg

_TABLES = """
CREATE TABLE IF NOT EXISTS employees (
    id text PRIMARY KEY,
    nom text NOT NULL,
    role text NOT NULL,
    jours_conges_restants integer NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS orders (
    id text PRIMARY KEY,
    client text NOT NULL,
    statut text NOT NULL,
    date_commande date NOT NULL,
    date_livraison_prevue date
);

CREATE TABLE IF NOT EXISTS tickets (
    id serial PRIMARY KEY,
    auteur text NOT NULL,
    titre text NOT NULL,
    description text NOT NULL,
    priorite text NOT NULL DEFAULT 'normale',
    statut text NOT NULL DEFAULT 'ouvert',
    cree_le timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit_log (
    id serial PRIMARY KEY,
    utilisateur text NOT NULL,
    action text NOT NULL,
    details jsonb NOT NULL DEFAULT '{}'::jsonb,
    horodatage timestamptz NOT NULL DEFAULT now()
);
"""

_PASSAGES = """
CREATE TABLE IF NOT EXISTS passages (
    id serial PRIMARY KEY,
    collection text NOT NULL,
    document text NOT NULL,
    section text NOT NULL,
    page integer NOT NULL,
    contenu text NOT NULL,
    embedding vector({dim}) NOT NULL
);
CREATE INDEX IF NOT EXISTS passages_collection_idx ON passages (collection);

-- Trace du modele d'embeddings utilise pour l'index, pour detecter un index perime
-- (ex. index construit avec Gemini puis requetes avec OpenAI : vecteurs incoherents).
CREATE TABLE IF NOT EXISTS index_meta (
    cle text PRIMARY KEY,
    valeur text NOT NULL
);
"""


def create_schema(conn_str: str, embedding_dim: int) -> None:
    """Cree l'extension pgvector et toutes les tables. Idempotent."""
    with psycopg.connect(conn_str, autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute(_TABLES)
        conn.execute(_PASSAGES.format(dim=embedding_dim))


def set_index_meta(conn_str: str, embedding_model: str, embedding_dim: int) -> None:
    """Enregistre le modele d'embeddings qui a servi a construire l'index."""
    with psycopg.connect(conn_str, autocommit=True) as conn:
        conn.execute(
            "INSERT INTO index_meta (cle, valeur) VALUES ('embedding_model', %s), "
            "('embedding_dim', %s) "
            "ON CONFLICT (cle) DO UPDATE SET valeur = EXCLUDED.valeur",
            (embedding_model, str(embedding_dim)),
        )


def get_index_meta(conn_str: str) -> dict[str, str]:
    """Lit les metadonnees de l'index. Dictionnaire vide si l'index n'existe pas."""
    try:
        with psycopg.connect(conn_str, autocommit=True, connect_timeout=3) as conn:
            rows = conn.execute("SELECT cle, valeur FROM index_meta").fetchall()
        return {str(k): str(v) for k, v in rows}
    except Exception:
        return {}
