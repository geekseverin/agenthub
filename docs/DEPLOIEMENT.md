# Déploiement

Ce guide explique comment mettre AgentHub en ligne gratuitement. Les offres gratuites
changent souvent : vérifiez les pages de tarif au moment où vous déployez.

## Comparaison des offres gratuites (constat de novembre 2026)

Hébergement d'un conteneur :

- Render, offre gratuite, service web Docker (512 Mo). Point faible : mise en veille
  après 15 minutes d'inactivité, premier appel lent (démarrage à froid). C'est l'offre
  conteneur gratuite la plus stable aujourd'hui.
- Hugging Face Spaces : les Spaces Docker sont passés en offre payante, seuls les Spaces
  statiques restent gratuits. Écarté.
- Fly.io, Railway, Koyeb : plus gratuits pour les nouveaux comptes. Écartés.

Base PostgreSQL avec l'extension pgvector :

- Neon, offre gratuite : 0,5 Go, pgvector inclus, pas de carte bancaire, mise en veille
  après 5 minutes. Recommandé.
- Supabase, offre gratuite : 500 Mo, pgvector inclus, projet en pause après une semaine
  d'inactivité. Bonne alternative.

Choix retenu : **Render** pour le conteneur et **Neon** pour la base. Les deux ont une
offre gratuite réelle, et l'application ne parle à la base que par la variable
`DATABASE_URL`, ce qui rend le changement d'hébergeur simple.

## Ce que vous devez faire à la main

Je ne peux pas créer vos comptes. Voici le pas à pas.

### 1. Base de données Neon

1. Créez un compte sur neon.tech, puis un projet (région Europe de préférence).
2. Dans le projet, ouvrez l'onglet SQL et activez l'extension une fois :
   `CREATE EXTENSION IF NOT EXISTS vector;` (le code la crée aussi au démarrage, mais
   c'est plus sûr de l'avoir fait).
3. Copiez la chaîne de connexion (format `postgresql://utilisateur:motdepasse@hote/db`).
   Gardez l'option `sslmode=require` si elle est proposée.

### 2. Clé Gemini

1. Sur aistudio.google.com, créez une clé d'API Gemini.
2. Ne la mettez jamais dans le dépôt. Elle ira dans les variables secrètes de Render.

### 3. Service Render

1. Créez un compte sur render.com et connectez votre dépôt GitHub `agenthub`.
2. Nouveau service web, type Docker. Render détecte le `Dockerfile`.
3. Dans les variables d'environnement du service, ajoutez :
   - `GEMINI_API_KEY` : votre clé (secret) ;
   - `DATABASE_URL` : la chaîne de connexion Neon (secret) ;
   - `AGENTHUB_BACKEND` : `postgres` ;
   - `AGENTHUB_LLM_MODE` : `auto` ;
   - `MLFLOW_TRACKING_URI` : `sqlite:///mlflow.db` (le suivi reste local au conteneur).
4. Port exposé : 8000. La route de santé `/health` sert au contrôle de Render.
5. Déployez.

### 4. Charger les données la première fois

Le conteneur démarre, mais la base est vide. Depuis l'onglet Shell de Render, ou en
lançant une fois la commande dans le service, exécutez :

```bash
python -m agenthub.scripts.seed
python -m agenthub.scripts.index
```

L'indexation appelle Gemini pour calculer les embeddings : elle consomme un peu de
quota, une seule fois. Vérifiez ensuite que l'interface répond sur l'URL publique.

## Démarrage à froid

L'offre gratuite met le service en veille après 15 minutes. Le premier appel après une
pause est lent (30 secondes ou plus). L'interface affiche un état d'attente. Pour une
démonstration à un recruteur, ouvrez l'URL une minute avant pour réveiller le service.

## Vérifier avant de déployer

En local, l'image doit démarrer et répondre :

```bash
make docker
docker run --rm -p 8000:8000 -e AGENTHUB_BACKEND=memory -e AGENTHUB_LLM_MODE=fake agenthub:latest
# puis, dans un autre terminal : curl http://127.0.0.1:8000/health
```
