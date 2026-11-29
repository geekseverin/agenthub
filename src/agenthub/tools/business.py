"""Outils metier concrets et construction du registre.

Chaque outil verifie les droits a partir du role authentifie, jamais du texte du
message, et ecrit une entree dans le journal d'audit.
"""

from __future__ import annotations

from agenthub.tools.registry import ToolContext, ToolDenied, ToolRegistry, ToolResult, ToolSpec


def _audit(ctx: ToolContext, action: str, details: dict[str, object]) -> None:
    ctx.repo.write_audit(ctx.user.user_id, action, details)


def solde_conges(ctx: ToolContext) -> ToolResult:
    """Solde de conges de l'utilisateur authentifie (ses propres donnees uniquement)."""
    emp = ctx.repo.get_employee(ctx.user.user_id)
    _audit(ctx, "solde_conges", {"user": ctx.user.user_id})
    if emp is None:
        return ToolResult(ok=False, message="Profil introuvable dans l'annuaire.")
    return ToolResult(
        ok=True,
        message=f"Il vous reste {emp.jours_conges_restants} jours de conges.",
        data={"jours_conges_restants": emp.jours_conges_restants},
    )


def statut_commande(ctx: ToolContext, numero_commande: str) -> ToolResult:
    """Statut d'une commande client."""
    if ctx.user.role != "sav":
        raise ToolDenied("consultation des commandes reservee au service client")
    order = ctx.repo.get_order(numero_commande)
    _audit(ctx, "statut_commande", {"commande": numero_commande, "trouvee": order is not None})
    if order is None:
        return ToolResult(ok=False, message=f"Aucune commande {numero_commande} dans le systeme.")
    livraison = (
        order.date_livraison_prevue.isoformat() if order.date_livraison_prevue else "a definir"
    )
    return ToolResult(
        ok=True,
        message=(
            f"Commande {order.id} pour {order.client} : statut {order.statut}, "
            f"livraison prevue le {livraison}."
        ),
        data={"statut": order.statut, "livraison_prevue": livraison},
    )


def rechercher_ticket(ctx: ToolContext) -> ToolResult:
    """Liste les tickets. L'employe ne voit que les siens, le SAV et l'IT voient tout."""
    auteur = ctx.user.user_id if ctx.user.role == "employe" else None
    tickets = ctx.repo.search_tickets(auteur)
    _audit(ctx, "rechercher_ticket", {"portee": auteur or "tous", "nombre": len(tickets)})
    if not tickets:
        return ToolResult(ok=True, message="Aucun ticket a afficher.", data={"tickets": []})
    lignes = [f"{t.id} ({t.statut}, {t.priorite}) : {t.titre}" for t in tickets]
    return ToolResult(
        ok=True,
        message="Tickets : " + " ; ".join(lignes),
        data={"tickets": [t.model_dump(mode="json") for t in tickets]},
    )


def creer_ticket(
    ctx: ToolContext, titre: str, description: str, priorite: str = "normale"
) -> ToolResult:
    """Cree un ticket. Appelee uniquement apres validation humaine."""
    ticket = ctx.repo.create_ticket(ctx.user.user_id, titre, description, priorite)
    _audit(ctx, "creer_ticket", {"ticket": ticket.id, "priorite": priorite})
    return ToolResult(
        ok=True,
        message=f"Ticket {ticket.id} cree. Le support informatique vous recontactera.",
        data={"ticket": ticket.model_dump(mode="json")},
    )


def build_registry() -> ToolRegistry:
    """Construit le registre avec les droits de la section 5 de l'architecture."""
    reg = ToolRegistry()
    reg.register(
        ToolSpec(
            nom="solde_conges",
            description="Solde de conges de l'utilisateur.",
            roles=("employe", "sav", "it_admin"),
            writes=False,
            func=solde_conges,
        )
    )
    reg.register(
        ToolSpec(
            nom="statut_commande",
            description="Statut d'une commande client.",
            roles=("sav",),
            writes=False,
            func=statut_commande,
        )
    )
    reg.register(
        ToolSpec(
            nom="rechercher_ticket",
            description="Consultation des tickets.",
            roles=("employe", "sav", "it_admin"),
            writes=False,
            func=rechercher_ticket,
        )
    )
    reg.register(
        ToolSpec(
            nom="creer_ticket",
            description="Creation d'un ticket, avec validation humaine.",
            roles=("employe", "sav", "it_admin"),
            writes=True,
            func=creer_ticket,
        )
    )
    return reg


__all__ = [
    "ToolContext",
    "ToolDenied",
    "ToolResult",
    "build_registry",
    "creer_ticket",
    "rechercher_ticket",
    "solde_conges",
    "statut_commande",
]
