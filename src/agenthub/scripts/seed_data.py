"""Donnees fictives de l'entreprise Fibre & Terroir (maison de linge en lin, Normandie).

Source unique des donnees, utilisee par le script de seed PostgreSQL et par le
backend en memoire. Toutes les donnees sont inventees.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from agenthub.db.models import Employee, Order, Ticket

_PRENOMS = [
    "Lucie",
    "Karim",
    "Sophie",
    "Antoine",
    "Fatou",
    "Hugo",
    "Clara",
    "Mehdi",
    "Jeanne",
    "Louis",
    "Awa",
    "Thomas",
    "Camille",
    "Yanis",
    "Elodie",
    "Nicolas",
    "Sarah",
    "Paul",
    "Nadia",
    "Marc",
    "Chloe",
    "Samuel",
    "Ines",
    "Olivier",
    "Rachel",
]
_NOMS = [
    "Moreau",
    "Benali",
    "Nguyen",
    "Lefevre",
    "Diallo",
    "Garnier",
    "Petit",
    "Haddad",
    "Rousseau",
    "Bernard",
    "Traore",
    "Dubois",
    "Lambert",
    "Cherif",
    "Fontaine",
    "Girard",
    "Cohen",
    "Martin",
    "Benssan",
    "Leroy",
    "Faure",
    "Weber",
    "Marchetti",
    "Blanc",
    "Levy",
]


def employees() -> list[Employee]:
    """25 employes, dont les trois profils de demonstration."""
    people: list[Employee] = [
        Employee(id="emp-014", nom="Lucie Moreau", role="employe", jours_conges_restants=18),
        Employee(id="sav-002", nom="Karim Benali", role="sav", jours_conges_restants=11),
        Employee(id="it-001", nom="Sophie Nguyen", role="it_admin", jours_conges_restants=9),
    ]
    roles = ["employe"] * 19 + ["sav"] * 2 + ["it_admin"] * 1
    for i in range(22):
        num = i + 1
        role = roles[i]
        prefix = {"employe": "emp", "sav": "sav", "it_admin": "it"}[role]
        people.append(
            Employee(
                id=f"{prefix}-{100 + num}",
                nom=f"{_PRENOMS[(i + 3) % len(_PRENOMS)]} {_NOMS[(i + 7) % len(_NOMS)]}",
                role=role,
                jours_conges_restants=5 + (num * 3) % 23,
            )
        )
    return people


def orders() -> list[Order]:
    """40 commandes clients de linge de maison."""
    clients = [
        "Hotel des Remparts",
        "Maison Lenotre",
        "La Table d'Augustin",
        "Gite du Bocage",
        "Camille Durand",
        "Residence Les Tilleuls",
        "Bistrot Le Pave",
        "Chambres d'Aubin",
        "Boutique Lin & Co",
        "Clinique Sainte-Anne",
    ]
    statuts = ["en preparation", "expediee", "livree", "en attente", "annulee"]
    out: list[Order] = []
    base = date(2026, 10, 1)
    for i in range(40):
        oid = str(4500 + i)
        statut = statuts[i % len(statuts)]
        commande = base + timedelta(days=i)
        livraison = commande + timedelta(days=7 + i % 5)
        out.append(
            Order(
                id=oid,
                client=clients[i % len(clients)],
                statut=statut,
                date_commande=commande,
                date_livraison_prevue=None if statut == "annulee" else livraison,
            )
        )
    return out


def tickets() -> list[Ticket]:
    """15 tickets informatiques prexistants."""
    seeds = [
        (
            "emp-101",
            "Imprimante atelier hors service",
            "La traceuse de patrons ne repond plus.",
            "haute",
            "en cours",
        ),
        (
            "emp-014",
            "Acces a l'ERP lent",
            "La fiche commande met trente secondes a s'ouvrir.",
            "normale",
            "ouvert",
        ),
        (
            "sav-002",
            "Casque telephonique muet",
            "Le micro du casque SAV ne fonctionne plus.",
            "normale",
            "resolu",
        ),
        (
            "emp-103",
            "Mot de passe oublie",
            "Impossible de me connecter a la messagerie.",
            "basse",
            "resolu",
        ),
        (
            "emp-108",
            "VPN qui coupe",
            "Le VPN se deconnecte toutes les dix minutes en teletravail.",
            "haute",
            "en cours",
        ),
        (
            "emp-110",
            "Ecran secondaire non detecte",
            "Le second ecran reste noir au branchement.",
            "basse",
            "ouvert",
        ),
        (
            "emp-115",
            "Logiciel de devis bloque",
            "Le module de devis se fige au lancement.",
            "normale",
            "ouvert",
        ),
        (
            "emp-102",
            "Demande de logiciel de retouche",
            "Besoin d'un acces a l'outil de retouche photo.",
            "basse",
            "ferme",
        ),
        (
            "sav-120",
            "Scanner code-barres defaillant",
            "Le scanner de l'expedition lit une fois sur deux.",
            "haute",
            "en cours",
        ),
        (
            "emp-106",
            "Boite mail pleine",
            "Je ne recois plus de courriels depuis ce matin.",
            "normale",
            "resolu",
        ),
        (
            "emp-112",
            "Telephone pro a configurer",
            "Nouveau telephone a parametrer pour les deplacements.",
            "basse",
            "ouvert",
        ),
        (
            "emp-104",
            "Wifi faible en entrepot",
            "La connexion saute dans la zone de stockage.",
            "normale",
            "en cours",
        ),
        (
            "emp-117",
            "Mise a jour bloquee",
            "La mise a jour systeme echoue a 80 pourcent.",
            "normale",
            "ouvert",
        ),
        (
            "emp-109",
            "Clavier defectueux",
            "Plusieurs touches ne repondent plus.",
            "basse",
            "resolu",
        ),
        (
            "it-001",
            "Audit des acces",
            "Revue trimestrielle des droits d'acces.",
            "normale",
            "en cours",
        ),
    ]
    out: list[Ticket] = []
    base = datetime(2026, 11, 1, 9, 0, tzinfo=UTC)
    for i, (auteur, titre, desc, prio, statut) in enumerate(seeds):
        out.append(
            Ticket(
                id=f"TK-{i + 1:04d}",
                auteur=auteur,
                titre=titre,
                description=desc,
                priorite=prio,
                statut=statut,
                cree_le=base + timedelta(days=i, hours=i % 6),
            )
        )
    return out
