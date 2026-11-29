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
cp .env.example .env     # renseignez GEMINI_API_KEY, ou laissez vide pour le mode factice
make setup               # dépendances (uv) et PostgreSQL + pgvector (docker compose)
make seed                # données fictives du système d'information
make index               # indexation des documents dans pgvector
make dev                 # interface et API sur http://localhost:8000
```

Sans clé Gemini, l'application démarre en mode modèle factice : les réponses sont
déterministes, mais tout le parcours fonctionne. Pour une démonstration sans aucune
infrastructure (ni base, ni clé) :

```bash
AGENTHUB_BACKEND=memory AGENTHUB_LLM_MODE=fake make dev
```

Autres commandes utiles : `make test` (tests), `make lint` (ruff et mypy),
`make eval` (évaluation complète), `make e2e` (tests de navigateur), `make models`
(liste des modèles Gemini réels disponibles avec votre clé), `make docker` (image).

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
- Connaissances : recherche vectorielle pgvector, embeddings Gemini, citations numérotées.
- Outils métier typés avec droits par rôle côté serveur et journal d'audit.
- Observabilité MLflow et journaux structurés (latence, jetons, coût, refus).
- Le code métier ne dépend pas du cadre d'agents ; l'accès aux données passe par des
  interfaces. Détails dans [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) et
  [docs/COMPRENDRE.md](docs/COMPRENDRE.md).

## Résultats d'évaluation

Le jeu compte 60 cas répartis en six catégories (section 9 de l'architecture). Le tableau
ci-dessous provient du **modèle factice** (exécutable sans clé) : le routage, les outils,
la validité des citations, le refus et la latence sont mesurés réellement sur le pipeline,
mais la fidélité aux sources (jugée par un second modèle) et la revue humaine ne sont
significatives qu'avec la vraie clé Gemini.

| Mesure | Résultat (modèle factice) | Objectif |
|---|---|---|
| Bon routage | 75,0 % | ≥ 90 % |
| Appel d'outil correct | 68,8 % | ≥ 90 % |
| Citation valide | 100,0 % | 100 % |
| Refus justifié | 95,2 % | ≥ 90 % |
| Faux refus | 43,6 % | ≤ 5 % |
| Latence p95 | 0,02 s | < 8 s |

Lecture honnête : le modèle factice est un routeur à mots clés avec des embeddings par
hachage. Il échoue sur les questions RH reformulées (d'où un routage et un taux de faux
refus médiocres), là où un vrai modèle comprend le sens. Ces chiffres valident le
pipeline, pas la qualité finale.

Pour les chiffres du modèle réel, avec le juge sur un autre modèle :

```bash
GEMINI_API_KEY=votre_cle make eval   # écrit evals/reports/latest.md
```

Le rapport complet, y compris le détail par catégorie et la table de revue humaine, est
dans [evals/reports/latest.md](evals/reports/latest.md).

## Limites connues

- Les chiffres d'évaluation publiés ici proviennent du modèle factice. Les chiffres réels
  demandent une clé Gemini et sont à régénérer avec `make eval`.
- Le modèle factice sert les tests et l'offline, pas la qualité réelle.
- Le nom du modèle d'embeddings par défaut (`gemini-embedding-001`) doit être confirmé au
  runtime avec `make models` ; l'architecture visait `gemini-embedding-2`.
- L'hébergement gratuit met le service en veille : premier appel lent après une pause.
- Le serveur MCP (étape 7) n'est pas implémenté, les outils restent des fonctions Python.

## Pistes d'amélioration

- Recherche hybride (vectorielle et mots clés) si l'évaluation réelle montre des questions
  mal retrouvées.
- Un juge sur un fournisseur différent de Gemini, pour un contrôle plus indépendant.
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
