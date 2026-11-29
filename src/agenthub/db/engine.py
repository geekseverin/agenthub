"""Pools de connexions psycopg3."""

from __future__ import annotations

from collections.abc import Callable

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


def _register_vector(conn: psycopg.Connection) -> None:
    register_vector(conn)


def make_pool(
    conn_str: str,
    *,
    with_vector: bool = False,
    autocommit: bool = False,
    min_size: int = 1,
    max_size: int = 4,
) -> ConnectionPool:
    """Cree un pool de connexions.

    `with_vector` enregistre le type vecteur pgvector sur chaque connexion.
    `autocommit` est requis par le checkpointer LangGraph.
    """
    kwargs: dict[str, object] = {"row_factory": dict_row, "autocommit": autocommit}
    configure: Callable[[psycopg.Connection], None] | None = (
        _register_vector if with_vector else None
    )
    pool = ConnectionPool(
        conninfo=conn_str,
        min_size=min_size,
        max_size=max_size,
        kwargs=kwargs,
        configure=configure,
        open=False,
    )
    pool.open()
    return pool
