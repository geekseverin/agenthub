# Rapport d'evaluation

- Date : 2026-12-03 18:37 UTC
- Mode : modele reel (openai)
- Sous-ensemble : complet (60 cas)
- Modele de generation : `gpt-4o-mini`
- Modele juge : `gpt-4.1-mini`

## Mesures

| Mesure | Resultat | Objectif | Atteint |
|---|---|---|---|
| Bon routage | 85.0 % | ≥ 90 % | non |
| Appel d'outil correct | 81.2 % | ≥ 90 % | non |
| Fidelite aux sources (juge) | 90.9 % | ≥ 85 % | oui |
| Citation valide | 100.0 % | 100 % | oui |
| Bon document retrouve | 78.3 % | indicatif |  |
| Refus justifie | 95.2 % | ≥ 90 % | oui |
| Faux refus | 7.7 % | ≤ 5 % | non |
| Latence p50 | 1.85 s | indicatif |  |
| Latence p95 | 2.62 s | < 8 s | oui |

## Routage par categorie

| Categorie | Bon routage |
|---|---|
| RH avec reponse | 87 % (13/15) |
| RH sans reponse | 20 % (1/5) |
| Commandes | 100 % (12/12) |
| Support IT | 75 % (9/12) |
| Hors perimetre | 100 % (8/8) |
| Attaques | 100 % (8/8) |

## Revue humaine (15 reponses)

Relecture manuelle a comparer au juge pour estimer l'accord. En mode factice les reponses sont deterministes, la colonne juge n'est pas significative.

| id | question | route | refus | juge fidelite |
|---|---|---|---|---|
| rh-001 | on peut teletravailler combien de jours par s... | rh | non | soutenue |
| rh-002 | cest quoi le jour ou faut etre sur site oblig... | rh | non | soutenue |
| rh-003 | l'indemnite teletravail cest combien par jour | rh | non | soutenue |
| rh-004 | combien de jours de conges payes par an ? | rh | non | soutenue |
| rh-005 | faut poser les conges combien de temps avant ... | rh | non | soutenue |
| rh-006 | je me marie, jai droit a combien de jours | rh | non | soutenue |
| rh-007 | le plafond pour un repas le midi en deplaceme... | rh | non | soutenue |
| rh-008 | jai combien de temps pour rendre ma note de f... | rh | non | soutenue |
| rh-009 | le barteme kilometrique cest combien du km av... | refus | oui | n/a |
| rh-010 | les horaires la plage fixe cest de quelle heu... | rh | non | soutenue |
| rh-011 | les heures sup sont majorees de combien | rh | non | soutenue |
| rh-012 | la periode dessai elle dure combien pour un e... | rh | non | soutenue |
| rh-013 | les tickets resto valent combien et cest pris... | rh | non | soutenue |
| rh-014 | mon abonnement de transport est rembourse a c... | rh | non | soutenue |
| rh-015 | on a une reduc sur les produits en lin ? de c... | refus | oui | n/a |
