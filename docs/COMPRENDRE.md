# Comprendre AgentHub

Ce guide sert à comprendre chaque partie du code et à l'expliquer en entretien. Il suit
l'organisation de `src/agenthub`.

## Vue d'ensemble

Une question d'employé entre par l'API, traverse un graphe d'orchestration (garde
d'entrée, routeur, assistant, garde de sortie), et ressort en flux avec ses sources. Le
code métier (RAG, outils, gardes) ne connaît pas LangGraph : seul le dossier `graph/` en
dépend, et l'accès aux données passe par des interfaces (`DocumentStore`, `SiRepository`).

Règle d'or du projet : tout parle à un modèle par l'interface `LLMClient`. Un modèle
factice déterministe (`llm/fake.py`) permet de tout faire tourner et tester sans clé.

## Les dossiers de src/agenthub

### config.py et domain.py
Chargement et validation de la configuration (variables d'environnement et YAML) et
types métier partagés (identité, source, usage, demande de validation). À lire en
premier car tout le reste s'appuie dessus.

### llm/
Couche modèle. Rôle : parler à Gemini, ou au modèle factice, derrière une seule
interface, avec reprise sur erreur, comptage des coûts et cache pour l'évaluation.
Trois fichiers à lire : `base.py` (l'interface `LLMClient`), `fake.py` (le modèle
factice, embeddings par hachage de mots), `gemini.py` (le client réel, reprise avec
attente progressive).

### rag/
Connaissances. Rôle : découper les documents, les stocker en vecteurs, retrouver les
passages pertinents et préparer les citations. Trois fichiers : `chunk.py` (découpage
par section), `store.py` (interface `DocumentStore` et version en mémoire),
`retrieve.py` (question vers passages cités, avec seuil de pertinence).

### tools/
Outils métier. Rôle : lire un solde de congés, un statut de commande, chercher et créer
des tickets, avec des droits par rôle et un journal d'audit. Trois fichiers :
`registry.py` (contexte, résultat, registre), `business.py` (les outils et leurs
droits), et le rôle vient toujours de l'identité, jamais du message.

### guards/
Garde-fous. Rôle : nettoyer le message entrant (longueur, masquage des données
personnelles, détection d'injection) et vérifier la réponse (citations valides, pas
d'identifiant interne). Trois fichiers : `input_guard.py`, `output_guard.py`, `pii.py`.

### graph/
Orchestration LangGraph. Rôle : assembler les nœuds (garde d'entrée, routeur,
assistants, validation humaine, garde de sortie), gérer la mémoire par un checkpointer
et l'interruption pour la validation humaine, et émettre le flux d'événements. Trois
fichiers : `state.py` (l'état partagé), `build.py` (l'assemblage du graphe),
`engine.py` (exécution d'un tour, ou flux d'événements).

### db/
Données. Rôle : pool de connexions psycopg3, schéma, dépôt du système d'information
(`SiRepository`) en version PostgreSQL ou en mémoire. Trois fichiers : `repo.py`,
`engine.py`, `schema.py`.

### api/
API FastAPI. Rôle : authentifier par clé de profil, limiter le débit, exposer `/v1/chat`
en flux SSE et la reprise de validation. Trois fichiers : `routes.py`, `auth.py`,
`sse.py` (le pont entre le graphe synchrone et le flux asynchrone).

### observability/
Suivi. Rôle : configurer MLflow et journaliser les indicateurs par requête (routage,
latence, jetons, coût, refus). Un fichier : `tracing.py`.

### assembly.py et main.py
`assembly.py` est la racine de composition : il construit le modèle, les données, les
outils, les récupérateurs et le graphe selon le backend (PostgreSQL ou mémoire) et le
mode du modèle (réel ou factice). `main.py` crée l'application FastAPI, sert l'interface
et câble le tout au démarrage.

## Le trajet complet d'une question

1. Le navigateur envoie `POST /v1/chat` avec la clé du profil choisi (`web/app.js`).
2. `api/auth.py` transforme la clé en identité (`UserContext`) et vérifie la limite de
   débit. Le rôle vient d'ici, jamais du message.
3. `api/routes.py` appelle `Engine.stream_turn`, et `api/sse.py` lance l'exécution du
   graphe dans un thread, puis relaie les événements en SSE.
4. `graph/build.py` a assemblé le graphe. Le message passe d'abord par la garde
   d'entrée (`graph/router.py` appelle `guards/input_guard.py`) : masquage des données
   personnelles, détection d'injection.
5. Le routeur (`graph/router.py`) demande au modèle une sortie structurée (`rh`,
   `commandes`, `it` ou `refus`) et applique les droits d'accès par rôle. Une injection
   détectée force un refus sans appeler le modèle.
6. L'assistant choisi (`graph/assistants.py`) agit : pour RH, il récupère des passages
   (`rag/retrieve.py`) et génère une réponse citée en flux ; pour les commandes, il
   extrait un numéro et appelle `tools/business.py` ; pour l'IT, il répond, consulte des
   tickets, ou prépare un ticket et déclenche la validation humaine.
7. La validation humaine (`graph/nodes.py`) interrompt le graphe. L'API renvoie la
   demande, l'employé décide dans l'interface, puis `POST /v1/approvals/{id}` reprend le
   graphe avec la décision ; le ticket n'est écrit qu'après accord.
8. La garde de sortie (`graph/nodes.py`) vérifie les citations et masque les
   identifiants internes, puis émet les sources et l'événement final avec latence,
   jetons et coût.
9. L'interface affiche le texte en flux, les citations cliquables et le panneau
   Coulisses.

## Dix questions d'entretien probables

1. Pourquoi LangGraph plutôt qu'une simple chaîne ? Pour le contrôle fin du flux, l'état
   persistant par conversation (checkpointer), et surtout l'interruption pour la
   validation humaine, qui suspend le graphe et le reprend avec la décision.

2. Comment la validation humaine marche-t-elle techniquement ? Le nœud IT prépare une
   demande, le nœud de validation appelle `interrupt()` de LangGraph, ce qui suspend
   l'exécution et persiste l'état. L'API renvoie la demande ; à la décision, on reprend
   avec `Command(resume=...)`. Le nœud n'écrit le ticket qu'après la reprise, donc une
   seule fois.

3. Comment empêchez-vous les réponses inventées ? Trois barrières : un seuil de
   pertinence (sous le seuil, l'assistant dit qu'il n'a pas trouvé, sans appeler le
   modèle), l'obligation de citer, et une garde de sortie qui supprime toute citation
   qui ne correspond à aucun passage fourni.

4. Comment gérez-vous les droits ? Le rôle vient de la clé authentifiée, jamais du
   message. Deux niveaux : l'accès à l'assistant (liste de rôles autorisés dans le YAML)
   et l'accès à chaque outil (rôles déclarés dans le registre). Un outil refusé renvoie
   une erreur claire que l'assistant transforme en réponse.

5. Comment testez-vous sans clé ni quota ? Un modèle factice déterministe implémente la
   même interface que Gemini. Ses embeddings utilisent un hachage de mots, donc la
   recherche documentaire fonctionne vraiment hors ligne. Tous les tests, l'interface et
   les tests de navigateur tournent ainsi, sans réseau.

6. Comment faites-vous le streaming si le SDK Gemini est synchrone ? Les nœuds émettent
   des événements (`route`, `token`, `source`) via le writer de LangGraph. L'API lance
   le graphe synchrone dans un thread et relaie ces événements vers un générateur
   asynchrone par une file, puis les envoie en SSE.

7. Comment est calculée l'évaluation, et pourquoi un autre modèle juge ? On mesure le
   routage, l'appel d'outil, la validité des citations, le refus et la latence par du
   code. La fidélité aux sources est jugée par un modèle différent du générateur, pour
   limiter le biais d'auto-évaluation, et 15 réponses sont relues à la main.

8. Pourquoi psycopg3 et pas un ORM ? pgvector s'intègre nativement à psycopg3, et le
   checkpointer LangGraph l'utilise déjà. Un seul pilote, moins de couches. L'accès reste
   derrière des interfaces, donc changer de couche d'accès reste local.

9. Comment protégez-vous les données personnelles et contre l'injection ? La garde
   d'entrée masque emails, téléphones, IBAN et numéros de sécurité sociale avant tout
   envoi au modèle et aux journaux, et détecte les formulations d'injection, qui forcent
   un refus. Les passages de documents sont présentés comme des données citées, pas comme
   des instructions.

10. Qu'est-ce qui reste faible, et comment l'amélioreriez-vous ? Le modèle factice sert
    les tests mais ne reflète pas la qualité réelle ; les vrais chiffres viennent du run
    avec la clé. Pistes : recherche hybride si des questions sont mal retrouvées, et un
    juge sur un fournisseur différent de Gemini pour un contrôle plus indépendant.
