# AgentHub

AgentHub est une plateforme d'assistants IA pour entreprise : un agent routeur dirige
chaque question vers le bon assistant (ressources humaines, commandes, support
informatique), qui répond à partir des documents et des données de l'entreprise. Chaque
réponse cite ses sources, respecte des droits par rôle, et toute action qui modifie des
données passe par une validation humaine. Le projet est mesuré par une batterie
d'évaluations chiffrées et conçu pour tourner sans clé, grâce à un modèle factice
déterministe.

L'entreprise, les documents et les données sont entièrement fictifs : Fibre & Terroir,
une maison de linge en lin de Normandie.

![Aperçu de l'interface](docs/captures/conversation-1440-light.png)

## Démarrage rapide

Dans un Codespace neuf (Python 3.12, Docker), cinq commandes suffisent :

```bash
cp .env.example .env     # renseignez OPENAI_API_KEY (ou GEMINI_API_KEY), ou laissez vide pour le mode factice
make setup               # dépendances (uv) et PostgreSQL + pgvector (docker compose)
make seed                # données fictives du système d'information
make index               # indexation des documents dans pgvector
make dev                 # interface et API sur http://localhost:8000
```

Sans clé du fournisseur configuré, l'application démarre en mode modèle factice : les
réponses sont déterministes, mais tout le parcours fonctionne. Le fournisseur par
défaut est OpenAI (`llm.provider` dans `config/config.yaml`), Gemini reste disponible
en alternative. Pour une démonstration sans aucune infrastructure (ni base, ni clé) :

```bash
AGENTHUB_BACKEND=memory AGENTHUB_LLM_MODE=fake make dev
```

Autres commandes utiles : `make test` (tests), `make lint` (ruff et mypy),
`make eval` (évaluation complète), `make e2e` (tests de navigateur), `make models`
(liste les modèles réels disponibles chez le fournisseur configuré avec votre clé),
`make docker` (image).

## Architecture en bref

```mermaid
flowchart TB
  U[Employé] --> UI[Interface de chat]
  UI --> API[API FastAPI, flux SSE]
  API --> ORCH[Orchestration LangGraph]
  ORCH --> GIN[Garde d'entrée] --> R[Routeur structuré]
  R --> RH[Assistant RH] & CMD[Assistant commandes] & IT[Assistant IT] & REF[Refus poli]
  RH --> RAG[(Documents, pgvector)]
  CMD --> SI[(Système d'information, PostgreSQL)]
  IT --> HITL[Validation humaine]
  RH & CMD & IT & HITL & REF --> GOUT[Garde de sortie] --> REP[Réponse et sources]
```

- API FastAPI, interface HTML, CSS et JavaScript natifs, servies ensemble.
- Orchestration LangGraph : gardes, routeur à sortie structurée, assistants, interruption
  pour la validation humaine, mémoire par checkpointer PostgreSQL.
- Connaissances : recherche vectorielle pgvector, embeddings du fournisseur configuré
  (OpenAI par défaut, Gemini en alternative), citations numérotées.
- Outils métier typés avec droits par rôle côté serveur et journal d'audit.
- Observabilité MLflow et journaux structurés (latence, jetons, coût, refus).
- Le code métier ne dépend pas du cadre d'agents ; l'accès aux données passe par des
  interfaces. Détails dans [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) et
  [docs/COMPRENDRE.md](docs/COMPRENDRE.md).

## Résultats d'évaluation

Le jeu compte 60 cas répartis en six catégories (section 9 de l'architecture), avec des
questions écrites comme de vrais messages d'employés (fautes légères, tournures orales).
Chiffres réels mesurés le 3 décembre 2026 avec le modèle réel (OpenAI, `gpt-4o-mini` pour
générer, `gpt-4.1-mini` comme juge, différent du générateur) :

| Mesure | Résultat | Objectif | Atteint |
|---|---|---|---|
| Bon routage | 83,3 % | ≥ 90 % | non |
| Appel d'outil correct | 81,2 % | ≥ 90 % | non |
| Fidélité aux sources (juge) | 90,5 % | ≥ 85 % | oui |
| Citation valide | 100,0 % | 100 % | oui |
| Refus justifié | 95,2 % | ≥ 90 % | oui |
| Faux refus | 15,4 % | ≤ 5 % | non |
| Latence p95 | 3,25 s | < 8 s | oui |

Lecture honnête : trois objectifs sur sept ne sont pas atteints. Le routage se trompe
surtout sur les questions RH formulées de façon indirecte (« c'est quoi le jour où faut
être sur site obligatoire » plutôt que « combien de jours de télétravail »), où le
routeur hésite parfois entre `rh` et `refus`. Le taux de faux refus, bien qu'encore
au-dessus de l'objectif, a été réduit de 23,1 % à 15,4 % après la correction d'un vrai
défaut de calibrage : le seuil de pertinence documentaire (0,58) avait été réglé pour
l'échelle de similarité de Gemini, qui n'est pas celle des embeddings OpenAI ; ramené à
0,40 après mesure directe des scores (détail dans
[docs/decisions.md](docs/decisions.md), 3 décembre 2026), le taux de bon document
retrouvé est passé de 47,8 % à 73,9 %. Reste un vrai manque de rappel sur le routage
des formulations indirectes, à traiter par un prompt de routeur plus explicite ou par
une recherche hybride (mots clés en plus du vectoriel).

Avant cette mise au point, le même jeu de 60 cas avec le modèle factice (routeur à mots
clés, embeddings par hachage, exécutable sans clé) servait à valider le pipeline sans
juger la qualité réelle ; voir l'historique dans
[evals/reports/latest.md](evals/reports/latest.md) et `docs/decisions.md`.

Pour rejouer l'évaluation :

```bash
OPENAI_API_KEY=votre_cle make eval   # écrit evals/reports/latest.md
```

Le rapport complet, y compris le détail par catégorie et la table de revue humaine, est
dans [evals/reports/latest.md](evals/reports/latest.md).

## Limites connues

- Trois objectifs d'évaluation sur sept ne sont pas atteints (bon routage, appel d'outil
  correct, faux refus) : voir la lecture honnête ci-dessus. Le système fonctionne mais
  n'est pas encore à la hauteur des seuils fixés avant mesure.
- Le modèle factice (sans clé) sert les tests et le développement hors ligne, pas une
  mesure de qualité : ses chiffres, gardés dans l'historique du rapport, sont nettement
  plus bas que ceux du modèle réel sur le routage et les faux refus.
- L'offre OpenAI n'a pas d'équivalent gratuit à celle de Gemini : surveillez votre
  consommation. L'hébergement gratuit met par ailleurs le service en veille : premier
  appel lent après une pause.
- Le serveur MCP (étape 7) n'est pas implémenté, les outils restent des fonctions Python.

## Pistes d'amélioration

- Réduire le taux de faux refus et améliorer le routage sur les questions RH formulées
  indirectement : prompt de routeur plus explicite, ou recherche hybride (vectorielle et
  mots clés) en complément du seuil de pertinence.
- Un juge sur un fournisseur différent de celui qui génère (OpenAI et Gemini sont tous
  deux supportés, pas encore utilisés simultanément), pour un contrôle plus indépendant.
- Un vrai fournisseur d'identité à la place des trois profils de démonstration.
- Exposer les outils par un serveur MCP (étape 7) pour les partager entre applications.
- Historique de conversation persistant côté interface, au delà de la session.

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) : architecture cible et état d'avancement.
- [docs/COMPRENDRE.md](docs/COMPRENDRE.md) : comprendre chaque module, le trajet d'une
  question, dix questions d'entretien.
- [docs/decisions.md](docs/decisions.md) : décisions et écarts assumés.
- [docs/DEPLOIEMENT.md](docs/DEPLOIEMENT.md) : mise en ligne gratuite, pas à pas.
- [docs/POSTS_LINKEDIN.md](docs/POSTS_LINKEDIN.md) : cinq brouillons de posts.
