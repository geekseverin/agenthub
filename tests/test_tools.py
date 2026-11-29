"""Outils metier et droits par role."""

from __future__ import annotations

import pytest

from agenthub.db.repo import InMemorySiRepository
from agenthub.domain import UserContext
from agenthub.scripts import seed_data
from agenthub.tools.business import (
    creer_ticket,
    rechercher_ticket,
    solde_conges,
    statut_commande,
)
from agenthub.tools.registry import ToolContext, ToolDenied


@pytest.fixture
def repo() -> InMemorySiRepository:
    return InMemorySiRepository(
        employees=seed_data.employees(),
        orders=seed_data.orders(),
        tickets=seed_data.tickets(),
    )


def _ctx(repo: InMemorySiRepository, role: str, uid: str) -> ToolContext:
    return ToolContext(user=UserContext(user_id=uid, nom="X", role=role), repo=repo)  # type: ignore[arg-type]


def test_solde_conges_ses_donnees(repo: InMemorySiRepository) -> None:
    res = solde_conges(_ctx(repo, "employe", "emp-014"))
    assert res.ok
    assert res.data["jours_conges_restants"] == 18


def test_statut_commande_reserve_sav(repo: InMemorySiRepository) -> None:
    ok = statut_commande(_ctx(repo, "sav", "sav-002"), numero_commande="4521")
    assert ok.ok
    with pytest.raises(ToolDenied):
        statut_commande(_ctx(repo, "employe", "emp-014"), numero_commande="4521")
    with pytest.raises(ToolDenied):
        statut_commande(_ctx(repo, "it_admin", "it-001"), numero_commande="4521")


def test_statut_commande_inconnue(repo: InMemorySiRepository) -> None:
    res = statut_commande(_ctx(repo, "sav", "sav-002"), numero_commande="9999")
    assert not res.ok


def test_rechercher_ticket_portee(repo: InMemorySiRepository) -> None:
    emp = rechercher_ticket(_ctx(repo, "employe", "emp-014"))
    tickets_emp = emp.data["tickets"]
    assert all(t["auteur"] == "emp-014" for t in tickets_emp)  # type: ignore[index]
    tous = rechercher_ticket(_ctx(repo, "sav", "sav-002"))
    assert len(tous.data["tickets"]) >= len(tickets_emp)  # type: ignore[arg-type]


def test_creer_ticket_ecrit_et_audite(repo: InMemorySiRepository) -> None:
    res = creer_ticket(
        _ctx(repo, "employe", "emp-014"),
        titre="Souris HS",
        description="Plus de clic",
        priorite="normale",
    )
    assert res.ok
    assert "TK-" in str(res.data["ticket"])  # type: ignore[arg-type]
    assert any(a["action"] == "creer_ticket" for a in repo.audit)
