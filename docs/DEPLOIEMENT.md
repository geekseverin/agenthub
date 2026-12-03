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

Choix retenu : **Render** pour le conteneur et sa base PostgreSQL managée. L'application
ne parle à la base que par la variable `DATABASE_URL`, ce qui rend le changement
d'hébergeur simple (Neon reste une alternative, voir plus bas).

## Déploiement guidé par le blueprint (le plus simple)

Le dépôt contient un fichier `render.yaml` qui décrit le service web et la base. Render
le lit automatiquement et provisionne tout. Il ne reste qu'une valeur à saisir à la
main : votre clé OpenAI.

Je ne peux pas créer votre compte Render ni y pousser à votre place. Voici le pas à pas.

1. **Clé OpenAI** : sur platform.openai.com, créez une clé d'API. Ne la mettez jamais
   dans le dépôt. Pensez à définir une limite de dépense mensuelle sur votre compte
   OpenAI : l'URL publique utilisera votre clé (voir l'avertissement coût plus bas).
2. **Compte Render** : créez un compte sur render.com et connectez votre compte GitHub.
3. **Nouveau Blueprint** : dans Render, « New » puis « Blueprint », sélectionnez le dépôt
   `agenthub`. Render lit `render.yaml`, crée le service web Docker et la base PostgreSQL,
   et câble `DATABASE_URL` tout seul.
4. **Clé secrète** : Render demande la seule variable marquée `sync: false`. Collez votre
   `OPENAI_API_KEY`.
5. **Déployez.** Au premier démarrage, comme `AGENTHUB_BOOTSTRAP=true`, l'application
   charge seule les données fictives et indexe les documents (un appel d'embeddings
   OpenAI, une seule fois). Aucune commande manuelle à lancer.
6. Vérifiez que l'interface répond sur l'URL publique fournie par Render, puis que
   `/health` renvoie `{"status":"ok"}`.

Si la base PostgreSQL de Render n'a pas l'extension `pgvector`, remplacez-la par une base
**Neon** (neon.tech, gratuit, pgvector inclus, sans carte) : créez-y un projet, lancez
une fois `CREATE EXTENSION IF NOT EXISTS vector;`, copiez la chaîne de connexion et
mettez-la dans `DATABASE_URL` côté Render à la place de la base managée.

## Avertissement coût et sécurité

Les trois clés de profil de démonstration (`demo-employe`, etc.) sont volontairement dans
le dépôt pour que la démo marche sans configuration. Sur une URL publique, n'importe qui
peut donc utiliser l'application, et chaque requête consomme votre quota OpenAI. La limite
de débit (30 requêtes par minute et par clé, dans `config/config.yaml`) borne l'abus, mais
ne l'empêche pas. Pour une démo à des recruteurs : définissez un plafond de dépense sur
votre compte OpenAI, et ne laissez pas l'URL en ligne en permanence.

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
