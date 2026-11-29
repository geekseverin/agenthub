"""Modeles de donnees du systeme d'information fictif."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel


class Employee(BaseModel):
    id: str
    nom: str
    role: str
    jours_conges_restants: int


class Order(BaseModel):
    id: str
    client: str
    statut: str
    date_commande: date
    date_livraison_prevue: date | None = None


class Ticket(BaseModel):
    id: str
    auteur: str
    titre: str
    description: str
    priorite: str
    statut: str
    cree_le: datetime
