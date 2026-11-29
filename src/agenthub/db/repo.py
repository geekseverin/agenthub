"""Depot du systeme d'information : interface et implementations."""

from __future__ import annotations

import itertools
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import Any, cast

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from agenthub.db.models import Employee, Order, Ticket


def _ticket_ref(numero: int) -> str:
    return f"TK-{numero:04d}"


class SiRepository(ABC):
    """Operations sur les donnees fictives de l'entreprise."""

    @abstractmethod
    def get_employee(self, user_id: str) -> Employee | None: ...

    @abstractmethod
    def get_order(self, order_id: str) -> Order | None: ...

    @abstractmethod
    def search_tickets(self, auteur: str | None) -> list[Ticket]: ...

    @abstractmethod
    def create_ticket(self, auteur: str, titre: str, description: str, priorite: str) -> Ticket: ...

    @abstractmethod
    def write_audit(self, utilisateur: str, action: str, details: dict[str, object]) -> None: ...


class PgSiRepository(SiRepository):
    """Implementation PostgreSQL."""

    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def get_employee(self, user_id: str) -> Employee | None:
        with self._pool.connection() as conn:
            row = conn.execute(
                "SELECT id, nom, role, jours_conges_restants FROM employees WHERE id = %s",
                (user_id,),
            ).fetchone()
        return Employee.model_validate(row) if row else None

    def get_order(self, order_id: str) -> Order | None:
        with self._pool.connection() as conn:
            row = conn.execute(
                "SELECT id, client, statut, date_commande, date_livraison_prevue "
                "FROM orders WHERE id = %s",
                (order_id,),
            ).fetchone()
        return Order.model_validate(row) if row else None

    def search_tickets(self, auteur: str | None) -> list[Ticket]:
        sql = "SELECT id, auteur, titre, description, priorite, statut, cree_le FROM tickets"
        params: tuple[object, ...] = ()
        if auteur is not None:
            sql += " WHERE auteur = %s"
            params = (auteur,)
        sql += " ORDER BY cree_le DESC LIMIT 20"
        with self._pool.connection() as conn:
            rows = cast(list[dict[str, Any]], conn.execute(sql, params).fetchall())
        return [Ticket.model_validate({**r, "id": _ticket_ref(r["id"])}) for r in rows]

    def create_ticket(self, auteur: str, titre: str, description: str, priorite: str) -> Ticket:
        with self._pool.connection() as conn:
            row = cast(
                "dict[str, Any] | None",
                conn.execute(
                    "INSERT INTO tickets (auteur, titre, description, priorite) "
                    "VALUES (%s, %s, %s, %s) "
                    "RETURNING id, auteur, titre, description, priorite, statut, cree_le",
                    (auteur, titre, description, priorite),
                ).fetchone(),
            )
            conn.commit()
        assert row is not None
        return Ticket.model_validate({**row, "id": _ticket_ref(row["id"])})

    def write_audit(self, utilisateur: str, action: str, details: dict[str, object]) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "INSERT INTO audit_log (utilisateur, action, details) VALUES (%s, %s, %s)",
                (utilisateur, action, Jsonb(details)),
            )
            conn.commit()


class InMemorySiRepository(SiRepository):
    """Implementation en memoire pour les tests et le mode hors infrastructure."""

    def __init__(
        self,
        employees: list[Employee] | None = None,
        orders: list[Order] | None = None,
        tickets: list[Ticket] | None = None,
    ) -> None:
        self._employees = {e.id: e for e in (employees or [])}
        self._orders = {o.id: o for o in (orders or [])}
        self._tickets = list(tickets or [])
        self.audit: list[dict[str, object]] = []
        start = len(self._tickets) + 1
        self._counter = itertools.count(start)

    def get_employee(self, user_id: str) -> Employee | None:
        return self._employees.get(user_id)

    def get_order(self, order_id: str) -> Order | None:
        return self._orders.get(order_id)

    def search_tickets(self, auteur: str | None) -> list[Ticket]:
        items = (
            self._tickets if auteur is None else [t for t in self._tickets if t.auteur == auteur]
        )
        return sorted(items, key=lambda t: t.cree_le, reverse=True)[:20]

    def create_ticket(self, auteur: str, titre: str, description: str, priorite: str) -> Ticket:
        ticket = Ticket(
            id=_ticket_ref(next(self._counter)),
            auteur=auteur,
            titre=titre,
            description=description,
            priorite=priorite,
            statut="ouvert",
            cree_le=datetime.now(UTC),
        )
        self._tickets.append(ticket)
        return ticket

    def write_audit(self, utilisateur: str, action: str, details: dict[str, object]) -> None:
        self.audit.append({"utilisateur": utilisateur, "action": action, "details": details})
