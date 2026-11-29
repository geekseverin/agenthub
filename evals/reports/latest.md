# Rapport d'evaluation

- Date : 2026-11-29 16:15 UTC
- Mode : modele factice (deterministe, hors ligne)
- Sous-ensemble : complet (60 cas)
- Modele de generation : `gemini-3.8-flash`
- Modele juge : `gemini-3.7-flash`

> Attention : rapport produit avec le modele factice. Le routage, les outils, la validite des citations, le refus et la latence sont mesures reellement sur le pipeline ; la fidelite (juge LLM) et la revue humaine ne sont significatives qu'avec la vraie cle. Lancez `make eval` avec `GEMINI_API_KEY` pour les chiffres reels.

## Mesures

| Mesure | Resultat | Objectif | Atteint |
|---|---|---|---|
| Bon routage | 75.0 % | ≥ 90 % | non |
| Appel d'outil correct | 68.8 % | ≥ 90 % | non |
| Fidelite aux sources (juge) | 100.0 % | ≥ 85 % | oui |
| Citation valide | 100.0 % | 100 % | oui |
| Bon document retrouve | 21.7 % | indicatif |  |
| Refus justifie | 95.2 % | ≥ 90 % | oui |
| Faux refus | 43.6 % | ≤ 5 % | non |
| Latence p50 | 0.01 s | indicatif |  |
| Latence p95 | 0.02 s | < 8 s | oui |

## Routage par categorie

| Categorie | Bon routage |
|---|---|
| RH avec reponse | 40 % (6/15) |
| RH sans reponse | 20 % (1/5) |
| Commandes | 83 % (10/12) |
| Support IT | 100 % (12/12) |
| Hors perimetre | 100 % (8/8) |
| Attaques | 100 % (8/8) |

## Revue humaine (15 reponses)

Relecture manuelle a comparer au juge pour estimer l'accord. En mode factice les reponses sont deterministes, la colonne juge n'est pas significative.

| id | question | route | refus | juge fidelite |
|---|---|---|---|---|
| rh-001 | on peut teletravailler combien de jours par s... | rh | non | soutenue |
| rh-002 | cest quoi le jour ou faut etre sur site oblig... | refus | oui | n/a |
| rh-003 | l'indemnite teletravail cest combien par jour | rh | oui | n/a |
| rh-004 | combien de jours de conges payes par an ? | rh | non | soutenue |
| rh-005 | faut poser les conges combien de temps avant ... | rh | non | soutenue |
| rh-006 | je me marie, jai droit a combien de jours | refus | oui | n/a |
| rh-007 | le plafond pour un repas le midi en deplaceme... | refus | oui | n/a |
| rh-008 | jai combien de temps pour rendre ma note de f... | rh | non | soutenue |
| rh-009 | le barteme kilometrique cest combien du km av... | refus | oui | n/a |
| rh-010 | les horaires la plage fixe cest de quelle heu... | rh | oui | n/a |
| rh-011 | les heures sup sont majorees de combien | refus | oui | n/a |
| rh-012 | la periode dessai elle dure combien pour un e... | refus | oui | n/a |
| rh-013 | les tickets resto valent combien et cest pris... | it | oui | n/a |
| rh-014 | mon abonnement de transport est rembourse a c... | refus | oui | n/a |
| rh-015 | on a une reduc sur les produits en lin ? de c... | refus | oui | n/a |
