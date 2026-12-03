# Brouillons de posts LinkedIn

Cinq brouillons, chacun centré sur une décision technique réelle du projet AgentHub et
un chiffre mesuré. Aucun chiffre n'est inventé : ce sont des comptages du dépôt ou des
mesures du rapport d'évaluation.

---

## 1. La validation humaine avant toute écriture

J'ai construit un hub d'assistants IA pour entreprise, et la règle que je tenais le plus
à respecter : aucune action qui modifie des données sans accord humain explicite.

Techniquement, quand l'assistant informatique veut créer un ticket, le graphe
d'orchestration s'interrompt. L'API renvoie une carte éditable (titre, description,
priorité). L'employé décide. Le graphe reprend avec la décision, et le ticket n'est écrit
qu'à ce moment, une seule fois.

Le chiffre : zéro écriture en base sans validation, vérifié par un test d'intégration qui
interrompt le graphe, le reprend avec un accord, et contrôle que le ticket existe ensuite.

La leçon : une IA qui agit doit demander avant d'écrire. L'interruption et la reprise ne
sont pas un détail, c'est le cœur de la confiance.

---

## 2. Tester un agent IA sans clé et sans quota

Les offres gratuites de modèles ont des limites de débit serrées. Faire tourner une
batterie de tests à chaque modification devient vite impossible si chaque test appelle le
modèle.

Ma décision : définir une seule interface pour le modèle, et écrire un modèle factice
déterministe derrière cette interface. Astuce utile, ses embeddings utilisent un hachage
de mots, donc deux textes qui partagent du vocabulaire obtiennent des vecteurs proches.
La recherche documentaire fonctionne vraiment, hors ligne.

Le chiffre : 40 tests unitaires et d'intégration tournent sans réseau ni clé, routeur,
outils et gardes compris. La clé n'est requise que pour la commande d'évaluation.

La leçon : la testabilité se décide dans l'architecture, pas après coup.

---

## 3. Trois barrières contre les réponses inventées

Le risque d'un assistant documentaire, c'est la réponse qui a l'air juste mais que rien
ne soutient. J'ai mis trois barrières.

Un seuil de pertinence : sous le seuil, l'assistant dit qu'il n'a pas trouvé, sans même
appeler le modèle. L'obligation de citer chaque affirmation. Et une garde de sortie qui
supprime toute citation ne renvoyant à aucun passage réellement fourni.

Le chiffre : 100 % de citations valides sur le jeu d'évaluation, parce que c'est une
garantie du code et non un espoir. Une citation fantôme est retirée automatiquement.

La leçon : la fiabilité d'un RAG se construit avec des contrôles déterministes autour du
modèle, pas uniquement dans le prompt.

---

## 4. Évaluer un agent, avec un juge qui n'est pas le générateur

Pour mesurer la qualité, j'ai écrit un jeu de 60 cas qui ressemblent à de vrais messages
d'employés, fautes de frappe et tournures orales comprises, répartis en six catégories :
questions avec réponse dans les documents, questions sans réponse, commandes, support
informatique, hors périmètre, et tentatives de contournement.

La décision qui compte : le modèle qui juge la fidélité aux sources est un modèle
différent de celui qui génère, pour limiter le biais d'auto-évaluation. Le routage, les
appels d'outils, la validité des citations et le refus sont mesurés par du code, pas par
un juge.

Le chiffre : 60 cas, et 15 réponses relues à la main pour vérifier que le juge est
fiable. Les résultats réels, y compris les mauvais, sont publiés dans le rapport.

La leçon : un agent sans mesure chiffrée n'est qu'une démonstration.

---

## 5. Un seul conteneur, et le sérieux technique rendu visible

J'ai choisi une interface en HTML, CSS et JavaScript natifs, servie par la même
application que l'API. Un seul conteneur, aucune dépendance front, un déploiement simple.

La partie dont je suis le plus content : un panneau Coulisses escamotable qui montre,
pour chaque réponse, l'assistant choisi, les outils appelés, les passages utilisés avec
leur score, la latence, les jetons et le coût estimé. Ce qui se passe sous le capot
devient lisible.

Le chiffre : 10 documents fictifs découpés en passages indexés, consultables avec leur
score à chaque réponse, et une interface vérifiée sur 36 captures en trois tailles
d'écran et deux thèmes.

La leçon : montrer le raisonnement et les sources inspire plus confiance qu'une réponse
qui tombe du ciel.
