# Journal des decisions

Format : contexte, decision, raison. Les ecarts avec `ARCHITECTURE.md` sont signales.

## 2026-11-29 - Consolidation du document d'architecture
- Contexte : deux fichiers coexistaient, `ARCHITECTURE.md` (racine, complet) et
  `docs/archetecture.md` (doublon plus court, nom mal orthographie).
- Decision : garder un seul fichier `docs/ARCHITECTURE.md` (section 12 du document le
  designe comme source de verite), supprimer le doublon.
- Raison : une seule source de verite evite les divergences.

## 2026-11-29 - Environnement du Codespace
- Contexte : Python 3.14 est le `python3` par defaut, mais plusieurs dependances
  (mlflow, langgraph) ne garantissent pas 3.14. Docker et Docker Compose sont presents.
  `GEMINI_API_KEY` n'est pas injecte dans le shell de build.
- Decision : epingler Python 3.12 (`.python-version`, `requires-python`), lancer
  PostgreSQL + pgvector via `docker-compose.yml`, et rendre l'application fonctionnelle
  sans cle grace a un modele factice deterministe.
- Raison : reproductibilite, et respect de la regle "aucun test ne depend de la cle
  hors evaluation".

## 2026-11-29 - Verification des API avant ecriture
- Contexte : regle d'or, ne pas se fier a la memoire.
- Versions resolues et verifiees par introspection : `langgraph` 1.2.24,
  `langgraph-checkpoint` 4.3.2 (+ `langgraph-checkpoint-postgres`), `google-genai` 3.6.1,
  `pgvector` 0.5.1, `fastapi` 0.165, `pydantic` 2.14, `mlflow-skinny` >= 2.18,
  `psycopg` 3.3, `sqlalchemy` 2.1.
- Points verifies dans le code installe :
  - `genai.Client(api_key=...)`, `client.models.generate_content(model, contents, config=GenerateContentConfig(...))`,
    `client.models.generate_content_stream(...)`, `client.models.embed_content(..., config=EmbedContentConfig(output_dimensionality=...))`,
    `client.models.list()`. Sortie structuree via `response_mime_type="application/json"` + `response_schema`.
  - LangGraph : `StateGraph`, `interrupt(value)`, `Command(resume=...)`,
    flux par `app.astream(..., stream_mode=["custom","updates"])`, evenements custom
    emis par `get_stream_writer()`, interruption visible sous la cle `__interrupt__`
    et via `get_state().tasks[0].interrupts`. Checkpointer Postgres par
    `AsyncPostgresSaver.from_conn_string(...)` + `.setup()`.

## 2026-11-29 - Noms de modeles Gemini
- Contexte : l'architecture cite `gemini-3.8-flash` et `gemini-embedding-2`. La
  documentation en ligne, consultee le jour meme, est incoherente selon les pages
  (3.6, 3.7, 3.8 Flash coexistent ; embeddings `gemini-embedding-001` stable ou
  `gemini-embedding-2-preview`). La cle n'etant pas disponible au build, impossible de
  lister les modeles reels.
- Decision : rendre tous les noms de modeles configurables (`config/config.yaml`),
  defaut generation `gemini-3.8-flash`, defaut embeddings `gemini-embedding-001`
  (stable confirme), dimension de sortie configurable (`embedding_dim`, defaut 1536).
  Ajouter `make models` (`agenthub.scripts.list_models`) pour lister les identifiants
  reels avec la cle, et un controle au demarrage qui verifie que le modele repond.
- Raison : les identifiants changent, il faut les confirmer au runtime, pas au build.
- Ecart assume vs architecture : `gemini-embedding-001` au lieu de `gemini-embedding-2`,
  le temps de confirmer le nom reel avec la cle. A ajuster dans `config.yaml` sans
  toucher au code.

## 2026-11-29 - MLflow allege et scoreurs maison
- Contexte : `mlflow` complet tire de lourdes dependances (scikit-learn, flask).
  L'API `mlflow.genai.evaluate` evolue vite.
- Decision : utiliser `mlflow-skinny` pour le tracing et la journalisation des runs,
  et implementer nos propres scoreurs (code + juge LLM) dans `evals/`.
- Raison : installation legere sur 2 coeurs, controle total du juge et des mesures,
  moins de surface d'API instable. L'observabilite MLflow degrade proprement si le
  module de tracing n'est pas disponible.
- Ecart assume vs architecture (section 9, "MLflow GenAI evaluate") : les scores sont
  calcules par du code maison puis journalises dans MLflow, au lieu de passer par
  `mlflow.genai.evaluate`.

## 2026-11-29 - psycopg3 brut plutot que SQLAlchemy
- Contexte : l'architecture (section 2, 13) cite SQLAlchemy pour l'acces aux donnees.
  pgvector s'integre nativement a psycopg3, et le checkpointer LangGraph utilise deja
  psycopg3.
- Decision : un seul pilote, psycopg3, pour le magasin vectoriel, le depot SI et les
  points de reprise du graphe. Les acces passent par les interfaces `DocumentStore` et
  `SiRepository`, donc l'isolation voulue par l'architecture est respectee.
- Raison : un seul pilote, support vectoriel direct, moins de couches. SQLAlchemy
  reste ajoutable derriere les interfaces si besoin.
- Ecart assume vs architecture : SQLAlchemy n'est pas utilise.

## 2026-11-29 - Graphe synchrone et pont vers le SSE asynchrone
- Contexte : le SDK google-genai est synchrone. Melanger streaming de tokens et
  noeuds asynchrones est fragile.
- Decision : noeuds, outils et appels modele synchrones ; checkpointer `PostgresSaver`
  synchrone ; l'endpoint SSE lance `graph.stream(...)` dans un thread et relaie les
  evenements vers un generateur asynchrone via une file. Tout le travail lourd reste
  hors de la boucle asyncio.
- Raison : simplicite et robustesse, pas de blocage de la boucle d'evenements.

## 2026-11-29 - Streaming applicatif plutot que streaming de tokens LangChain
- Contexte : l'architecture veut un flux de tokens. Nous appelons `google-genai`
  directement, pas un modele LangChain, donc le mode `messages` de LangGraph ne capte
  pas les tokens automatiquement.
- Decision : les noeuds emettent des evenements (`route`, `token`, `source`,
  `approval_required`) via `get_stream_writer()` et le mode de flux `custom`. L'API
  relaie ces evenements en SSE.
- Raison : vrai streaming de tokens, evenements structures, sans coupler le code a
  LangChain.

## 2026-12-01 - Modeles "lite" plutot que "flash" complets, OpenRouter ecarte
- Contexte : avec la vraie cle Gemini enfin chargee (voir decision suivante), premiere
  verification reelle des modeles configures (`gemini-3.6-flash` pour la generation,
  `gemini-3.7-flash` pour le juge). Les trois versions Flash completes testees
  (3.6, 3.7, 3.8) renvoient toutes une erreur 503 "forte demande" au 1er decembre 2026.
  La question d'utiliser OpenRouter comme fournisseur alternatif a ete posee pour
  accelerer les reponses.
- Decision : rester sur l'API Gemini directe, mais basculer sur des variantes "-lite" :
  `gemini-3.5-flash-lite` pour la generation (confirme a 0,49 s), `gemini-3.1-flash-lite`
  pour le juge (confirme a 1,71 s, modele different du generateur). Un tour complet
  mesure (routeur + RAG + generation) prend 1,63 s. `gemini-2.5-flash-lite` est
  deprecie (404) et `gemini-omni-flash-preview` a un quota gratuit nul (429).
- Raison : OpenRouter ajoute un saut reseau vers le fournisseur reel et ses modeles
  gratuits sont generalement plus mis en file d'attente que l'API directe de Google ;
  ce n'aurait pas resolu une saturation du cote du modele lui-meme. Le vrai probleme
  etait la charge temporaire sur les modeles Flash complets, pas le fournisseur : les
  variantes lite, plus petites et moins demandees, repondent normalement.
- Ecart assume vs architecture : `gemini-3.5-flash-lite` et `gemini-3.1-flash-lite` au
  lieu de `gemini-3.8-flash` / `gemini-3.7-flash`. A reverifier avec `make models` si
  la demande sur les modeles complets redevient normale ; ce sont des variantes plus
  legeres, donc une qualite de reponse probablement un peu inferieure sur des cas
  complexes, a surveiller dans `make eval`.

## 2026-12-01 - Variable Codespaces vide qui masquait la cle dans .env
- Contexte : `GEMINI_API_KEY` etait bien renseignee dans `.env`, mais `make models`
  et l'application la traitaient comme absente. Diagnostic : GitHub Codespaces injecte
  `GEMINI_API_KEY=""` (chaine vide) dans l'environnement du shell quand le secret
  Codespaces correspondant n'est pas configure ou est vide. `pydantic-settings` lit
  l'environnement du systeme avant le fichier `.env`, et une cle presente meme vide y
  est prioritaire par defaut (`env_ignore_empty=False`).
- Decision : `env_ignore_empty=True` dans `Settings.model_config`, pour qu'une
  variable d'environnement vide laisse la main au fichier `.env`.
- Raison : `.env` est le mecanisme documente pour le developpement local (section 3),
  il doit pouvoir fournir la cle meme quand Codespaces exporte une variable vide.

## 2026-12-03 - Fournisseur de modele configurable, bascule sur OpenAI GPT
- Contexte : l'utilisateur dispose desormais d'une cle OpenAI et demande a l'utiliser
  a la place de Gemini. L'architecture (section 13) avait choisi Gemini pour l'offre
  gratuite ; ce choix n'est plus celui de l'utilisateur.
- Decision : generaliser la couche modele plutot que remplacer Gemini. Ajout de
  `src/agenthub/llm/openai_client.py` (`OpenAIClient`), implementant la meme
  interface `LLMClient` que `GeminiClient` (verifie sur le SDK `openai` 3.63.0 reellement
  installe : `chat.completions.create` pour generer et diffuser, `chat.completions.parse`
  pour la sortie structuree avec `response_format=<classe Pydantic>`, `embeddings.create`
  avec le parametre `dimensions`, `models.list` pour l'inventaire). `config/config.yaml`
  gagne un champ `llm.provider` (`openai` ou `gemini`) qui selectionne le client dans
  `llm/factory.py`. `Settings` porte desormais `openai_api_key` en plus de
  `gemini_api_key`, avec `Settings.api_key_for(provider)` et `Settings.is_fake(provider)`
  qui remplacent l'ancienne propriete `use_fake_llm` liee a Gemini seul.
- Raison : l'isolation deja en place (section 13, "le code metier ne depend pas du
  cadre d'agents") s'applique aussi au fournisseur de modele : changer de fournisseur
  reste un ajout local (`llm/openai_client.py` + une ligne de configuration), sans
  toucher au routeur, aux assistants, au RAG ni a l'evaluation. Garder le client Gemini
  plutot que le supprimer permet de revenir en arriere par un simple changement de
  `llm.provider`, sans perte de code deja teste.
- Ecart assume vs architecture : le fournisseur par defaut n'est plus Gemini mais
  OpenAI (`config/config.yaml`, `llm.provider: "openai"`). Cela change aussi la
  contrainte de cout zero de la section 1 : l'offre OpenAI est payante a l'usage, sans
  equivalent de l'offre gratuite Gemini. Les noms de modeles OpenAI places dans
  `config.yaml` (`gpt-4.1-mini`, `text-embedding-3-small`, `gpt-4o-mini` pour le juge)
  sont des choix raisonnables mais non verifies avec une vraie cle au moment de l'ecriture
  de cette decision ; a confirmer avec `make models` des que `OPENAI_API_KEY` est
  renseignee dans `.env`, en suivant la meme regle d'or que pour Gemini.

## 2026-12-03 - Modeles OpenAI confirmes, et bug reel trouve en assistant RH
- Contexte : cle OpenAI renseignee dans `.env`. `make models` liste les modeles reels ;
  mesure de latence sur 5 candidats avec un appel minimal chacun : `gpt-4o-mini` 0,86 s,
  `gpt-5.4-nano` 1,10 s (mais reponse verbeuse avec emoji, hors ton de l'interface),
  `gpt-5.4-mini` 1,12 s, `gpt-5-mini` 1,29 s (reponse VIDE avec max_completion_tokens=20,
  vraisemblablement un modele de raisonnement qui consomme les jetons alloues en
  reflexion interne), `gpt-4.1-mini` 1,98 s.
- Decision : `generation_model: gpt-4o-mini` (le plus rapide, sur le chemin critique de
  la conversation), `judge_model: gpt-4.1-mini` (differe du generateur comme l'exige la
  section 9, vitesse moins critique car hors ligne). `embedding_model:
  text-embedding-3-small`, confirme a la dimension 1536 (`dimensions=1536` dans l'appel).
  Sortie structuree verifiee avec `chat.completions.parse(response_format=RouteDecision)`
  sur `gpt-4o-mini` : route correcte en 0,93 s.
- Bug reel trouve en testant un tour complet avec le vrai modele : la question "il me
  reste combien de jours de conges" appelait bien l'outil `solde_conges` (18 jours
  renvoyes), mais la reponse finale disait ne pas pouvoir repondre et invitait a
  contacter le service RH. Cause : `config/prompts/rh.md` n'expliquait que le cas des
  passages de documents ("tu reponds uniquement a partir des passages... si les passages
  ne contiennent pas la reponse, tu le dis clairement") et ne mentionnait jamais les
  resultats d'outils. Le modele, suivant l'instruction a la lettre, refusait malgre la
  donnee presente dans le prompt. Le modele factice ne pouvait pas reveler ce bug : sa
  logique de composition renvoie un texte generique des qu'un bloc outil est present,
  sans jamais passer par les vraies regles du prompt.
- Correction : `config/prompts/rh.md` distingue maintenant explicitement les regles
  generales (passages de documents, citation obligatoire) des questions personnelles
  (bloc "Resultat outil", reponse directe sans citation). Reverifie avec le vrai modele :
  les deux formulations testees repondent correctement "18 jours", sans regression sur
  la citation documentaire (teletravail.md) ni sur le refus hors sujet.
- Lecon pour la suite : un test reel de bout en bout avec chaque assistant qui combine
  un outil et une source documentaire devrait faire partie de la verification a chaque
  changement de prompt, le modele factice ne suffisant pas a couvrir ce cas. A envisager
  comme cas supplementaire dans `evals/dataset.jsonl` (aucun cas actuel ne combine
  explicitement solde_conges et une question RH personnelle).

## 2026-12-03 - Seuil de pertinence RAG recalibre pour OpenAI (0,58 -> 0,40)
- Contexte : premiere evaluation complete (60 cas) avec la vraie cle OpenAI : bon
  routage 85 % (objectif 90 %), bon document retrouve seulement 47,8 %. Inspection
  directe des scores de similarite cosinus retournes par `text-embedding-3-small` sur
  des questions du jeu d'evaluation : les reformulations naturelles de la section 9
  ("cest quoi le jour ou faut etre sur site obligatoire", "je me marie, jai droit a
  combien de jours", "les tickets resto valent combien...") retrouvent bien le bon
  document en premiere position, mais avec un score de 0,43 a 0,53 -- sous le seuil de
  0,58 calibre a l'origine pour l'echelle de Gemini. Des questions reellement hors sujet
  ("salle de sport", "place de parking", "chien au bureau") plafonnent a 0,33-0,36. Des
  questions a fort recouvrement lexical avec le document ("combien de jours de
  teletravail par semaine") scorent 0,71-0,74 et passaient deja le seuil.
- Decision : `rag.relevance_threshold` passe de 0,58 a 0,40, au milieu de l'intervalle
  separant clairement les deux populations mesurees (marge d'environ 0,04 a 0,07 de
  chaque cote). Reverifie sur 5 questions hors sujet et 2 reformulations : les hors
  sujet continuent de router vers `refus` ou de ne retrouver aucune source, les
  reformulations retrouvent desormais le bon document et sont correctement citees.
  Verifie aussi qu'une question topique mais sans reponse precise (duree du conge
  paternite, non documentee) retrouve des passages sur les conges sans que le modele
  invente une duree : il dit explicitement que l'information n'est pas precisee.
- Raison : ce n'est pas un ajustement pour faire passer l'evaluation a tout prix
  (section 9, regle explicite), mais la correction d'un defaut reel et mesure : le
  seuil avait ete fixe pour l'echelle de similarite de Gemini et n'avait jamais ete
  recalibre pour OpenAI, dont les embeddings produisent des scores plus bas pour les
  memes paires question/document. Le changement est justifie par des scores mesures,
  pas par un objectif d'evaluation a atteindre.
- Limite assumee : les exemples utilises pour mesurer les deux populations (requetes
  topiques vs hors sujet) proviennent en partie du jeu d'evaluation lui-meme (`rhx-*`
  pour le hors sujet, questions proches de `rh-002/006/013` pour les reformulations).
  La reevaluation complete qui suit n'est donc pas une validation totalement
  independante de ce seuil. Une calibration plus rigoureuse utiliserait des questions
  tenues a l'ecart du jeu de mesure.

## 2026-12-03 - Index perime detecte, route accueil ajoutee
- Contexte (bug critique trouve en usage reel) : l'application repondait "je n'ai pas
  trouve" a des questions pourtant documentees (ex. "plafond pour un repas de midi",
  present dans notes-de-frais.md). Cause : l'index PostgreSQL avait ete construit avec
  les embeddings Gemini, puis le fournisseur est passe a OpenAI sans relancer
  `make index`. On comparait des vecteurs OpenAI (requete) a des vecteurs Gemini
  (passages) : similarite ~0,04, aucun passage au-dessus du seuil. Mesure directe a
  l'appui.
- Decision 1 : garde-fou contre l'index perime. Nouvelle table `index_meta` qui stocke
  le modele d'embeddings ayant servi a l'index (`set_index_meta` dans le script
  d'indexation). Au demarrage (backend PostgreSQL), `assembly._verifier_index` compare
  ce modele a celui configure et journalise un avertissement clair en cas de decalage
  ("index perime... relancez make index") ou d'absence d'index. Ne bloque pas le
  demarrage, mais rend le probleme visible au lieu de reponses silencieusement fausses.
- Decision 2 : nouvelle route `accueil` pour les salutations et demandes d'aide
  generale. En usage reel, "bonjour", "hello", "merci", "que peux-tu faire" tombaient
  dans `refus` avec un message froid ("hors du cadre de mes missions"), ce qui donnait
  l'impression que l'assistant ne savait rien faire. La route `accueil` (ajoutee au type
  `Route`, au prompt du routeur, au routeur factice, au graphe) repond chaleureusement,
  nomme la personne et liste les capacites, sans appeler d'outil ni de recherche (donc
  tres rapide, 0,85 a 1,1 s mesure). Les vraies tentatives hors sujet ou de contournement
  restent en `refus` : la securite n'est pas affaiblie, verifie (recette de gateau,
  injection -> refus).
- Raison : un index perime qui echoue en silence est le pire cas (l'utilisateur croit
  que le systeme ne sait rien, alors que la donnee est la) ; le garde-fou transforme ce
  silence en avertissement. Et un assistant qui refuse de dire bonjour parait casse, meme
  s'il est techniquement "dans son perimetre" : la route accueil corrige l'experience
  sans elargir la surface de risque.
- Note : le routeur reel (prompt) a aussi ete etoffe (plus de mots cles RH, consigne de
  preferer une categorie metier a refus en cas de doute). Les chiffres d'evaluation du
  README sont reactualises apres ce changement.
