# 08 — Docker et Docker Compose (outil de déploiement, facultatif au départ)

| | |
|---|---|
| Rôle | Empaqueter l'API dans une image reproductible ; lancer une pile locale complète (Qdrant Server + API) |
| Obligatoire ? | **Non** : les séances 2–4 fonctionnent entièrement avec `uv`. Recommandé à partir de la séance 3 (Qdrant Server local) et en séance 5 (image déployée sur Render) |
| Installation | Linux : <https://docs.docker.com/engine/install/> · Windows/macOS : Docker Desktop <https://docs.docker.com/desktop/> |
| Coût | Docker Engine gratuit ; Docker Desktop gratuit pour l'enseignement et l'usage personnel |

Docker n'est pas un sujet du cours : c'est un outil. Les fichiers sont fournis et commentés ; il
suffit de connaître les quelques commandes ci-dessous et de comprendre **ce que contient l'image**.

## Vérifier l'installation

```bash
docker --version          # validé : Docker 29.1.3
docker compose version    # validé : Docker Compose v2.40.3
docker run --rm hello-world
```

Sous Linux, sans `sudo` : `sudo usermod -aG docker $USER` puis se reconnecter.

## L'image de l'API (`Dockerfile`)

Points de conception (à lire dans le fichier) :

- base `python:3.12-slim`, dépendances installées avec `uv sync --locked` à partir de `uv.lock`
  → mêmes versions que sur le poste et dans la CI ;
- deux étapes de copie : les dépendances sont mises en cache tant que `uv.lock` ne change pas ;
- utilisateur **non root** ; seul `/app/var` est accessible en écriture ;
- le port est lu dans `$PORT` (8000 par défaut, 10000 sur Render) ;
- l'argument `EXTRAS` choisit ce qui est installé :

| `EXTRAS` | Contenu | Taille d'image | Usage |
|---|---|---|---|
| `--extra api` (défaut) | FastAPI, client Qdrant, client OpenAI, Langfuse ; **pas de modèle** | 499 Mo | Render, avec Qdrant Cloud (embeddings côté serveur) |
| `--extra api --extra local` | + FastEmbed / ONNX Runtime | 693 Mo | Pile locale avec Qdrant Server |

`.dockerignore` exclut `.env`, `.venv`, les caches et `docs/` : **aucun secret n'entre dans l'image**.
Les secrets sont fournis à l'exécution (`--env-file`, variables de la plateforme).

### Construire et lancer l'image seule (comme sur Render)

```bash
docker build -t ragkit-api .
docker run --rm -p 8000:8000 --env-file .env --memory 512m --cpus 0.1 ragkit-api
curl -s localhost:8000/health
```

`--memory 512m --cpus 0.1` reproduit l'instance gratuite de Render **avant** de déployer.
Mesuré : cgroup 119 Mo, démarrage ~42 s avec 0,1 CPU (le temps est dominé par l'import des
bibliothèques Python sur un CPU très limité).

## La pile locale complète (`compose.yaml`)

```text
┌──────────────┐  http://qdrant:6333  ┌──────────────────┐
│ api :8000     │ ───────────────────► │ qdrant :6333      │
│ FastAPI       │                      │ Qdrant Server     │
│ + FastEmbed   │                      │ volume qdrant_data│
└──────┬───────┘                      └──────────────────┘
       │ HTTPS : Groq (LLM), Langfuse (traces, facultatif)
```

```bash
docker compose up -d --build                                     # construire et démarrer
docker compose exec api python scripts/ingest.py data/sample --recreate
curl -s -X POST localhost:8000/ask -H 'content-type: application/json' \
     -d '{"query":"Quelle est la puissance du compresseur AC55 ?"}'
docker compose logs -f api                                        # suivre les logs
docker compose down                                               # arrêter (les volumes sont conservés)
docker compose down -v                                            # arrêter et supprimer les données
```

Ce que fait `compose.yaml` :

- lit `.env` pour `LLM_*` et `LANGFUSE_*` ;
- **remplace** `QDRANT_URL` par le Qdrant Server local et force `EMBEDDING_INFERENCE=client`,
  car Qdrant open source ne calcule pas les embeddings denses (voir [04-qdrant.md](04-qdrant.md)) ;
- force `FASTEMBED_CACHE_PATH=/app/var/models` (volume nommé `models`), pour que le modèle
  (~470 Mo) ne soit téléchargé qu'une fois et qu'un éventuel chemin du poste défini dans `.env`
  ne soit pas utilisé dans le conteneur ;
- monte `./data` en lecture seule : les documents ajoutés sur le poste sont visibles sans
  reconstruire l'image.

Interface d'administration de Qdrant : <http://localhost:6333/dashboard>.

### Résultats mesurés

| Mesure | Résultat |
|---|---|
| `docker compose up -d --build` (cache de build présent) | 19 s |
| Première ingestion (téléchargement des modèles dans le volume `models`, puis 11 fragments) | 9,3 s |
| `/ask` (processus chaud, Qdrant local + Groq) | 0,30–0,36 s |
| Mémoire du conteneur `api` (modèle e5-small chargé) | ~890 Mo |
| Mémoire du conteneur `qdrant` | ~117 Mo |
| Images | `api` 693 Mo, `qdrant/qdrant:v1.20.3` 286 Mo |

`/health` renvoie `"vector_store": "remote"` (Qdrant joint par le réseau) et
`"embedding_inference": "client"`. La pile complète demande donc **~1 Go de RAM** : confortable
sur un poste de 8 Go, impossible sur une instance gratuite de 512 Mo.

## Erreurs fréquentes

| Symptôme | Cause | Solution |
|---|---|---|
| `permission denied while trying to connect to the Docker daemon socket` | Utilisateur hors du groupe `docker` | `sudo usermod -aG docker $USER`, se reconnecter |
| `port is already allocated` | 8000 ou 6333 déjà utilisé (API lancée avec `uv run`, autre Qdrant) | Arrêter l'autre processus ou changer le port publié (`"8001:8000"`) |
| `PermissionError: … /app/var/...` | Volume créé par une ancienne image avec un autre propriétaire | `docker compose down -v` puis relancer |
| Conteneur `api` tué (`exit code 137`) | Mémoire insuffisante (FastEmbed ~0,9 Go) | Allouer ≥ 2 Go à Docker Desktop ; ou image par défaut + Qdrant Cloud |
| `InferenceService URL not configured` | Pile locale avec `EMBEDDING_INFERENCE=server` | Valeur forcée à `client` dans `compose.yaml` ; ne pas la retirer |
| L'API ne voit pas les modifications du code | L'image contient le code au moment du build | `docker compose up -d --build` |
| Build lent la première fois | Téléchargement de la base et des dépendances | Normal ; les builds suivants utilisent le cache |
