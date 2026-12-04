# 04 — Qdrant (base vectorielle)

| | |
|---|---|
| Rôle | Stockage des vecteurs, recherche dense, BM25 et hybride ; calcul des embeddings côté serveur (Cloud) |
| Obligatoire ? | **Qdrant Local : oui (séance 2, sans compte)**. Qdrant Cloud : recommandé en séance 3, **requis en séance 5** (déploiement gratuit) |
| Inscription | <https://cloud.qdrant.io/signup> |
| Coût | Cluster *Free tier* gratuit, sans carte bancaire |
| Variables `.env` | `QDRANT_URL`, `QDRANT_API_KEY`, `QDRANT_COLLECTION`, `EMBEDDING_INFERENCE` |

## Pourquoi Qdrant ?

Un même client Python (`qdrant-client`) et une même API couvrent **trois modes de déploiement**,
ce qui permet de faire évoluer l'architecture sans réécrire le code :

| Mode | `QDRANT_URL` | Embeddings | Usage |
|---|---|---|---|
| **Qdrant Local** (embarqué, fichiers dans `.qdrant/`) | vide | locaux (FastEmbed) | Séances 2–4, tests unitaires (`:memory:`) |
| **Qdrant Server** (Docker) | `http://localhost:6333` | locaux (FastEmbed) | Pile locale complète, plusieurs processus ([08-docker.md](08-docker.md)) |
| **Qdrant Cloud** (géré) | `https://<cluster>.cloud.qdrant.io` | **calculés par le cluster** (*Cloud Inference*) | Déploiements gratuits, séances 5–7 |

Qdrant prend en charge nativement les vecteurs denses, les vecteurs creux (BM25, SPLADE), les
multivecteurs (ColBERT), la fusion hybride (RRF) et le filtrage par métadonnées.

Alternatives : pgvector (PostgreSQL, idéal si une base relationnelle existe déjà), Weaviate,
Milvus/Zilliz, Chroma (simple, prototypage), LanceDB (embarqué), Elasticsearch/OpenSearch (BM25
mature + kNN), Pinecone (géré uniquement).

## 1. Créer le compte et le cluster gratuit

1. Ouvrir <https://cloud.qdrant.io/signup> → s'inscrire (Google, GitHub ou e-mail).
2. Répondre au questionnaire d'accueil s'il apparaît (facultatif).
3. **Clusters → Create Cluster**.
4. Choisir **Free** (*Free tier*). Ne pas choisir *Standard* (payant).
5. *Cloud provider* / *Region* : seules les régions proposées pour l'offre gratuite sont
   sélectionnables. Validé : **GCP `europe-west3` (Francfort)**, la plus proche du Maroc.
6. *Cluster name* : `inpt-agentic-rag` → **Create**.
7. Attendre l'état **Healthy** (1 à 3 minutes).

![Cluster gratuit : 1 nœud, 0,5 vCPU, 1 GiB RAM, 4 GiB disque](screenshots/04-qdrant-free-cluster.png)

## 2. Créer la clé API du cluster

1. Ouvrir le cluster → onglet **API Keys** → **Create**.
2. Nom : `inpt-agentic-rag` ; accès en lecture/écriture sur le cluster ; expiration à votre
   convenance.
3. Copier la clé : elle n'est affichée **qu'une seule fois**.
4. Copier aussi l'**URL du cluster** (onglet *Overview*, de la forme
   `https://xxxxxxxx-xxxx-….europe-west3-0.gcp.cloud.qdrant.io`). L'URL n'est pas un secret au
   sens strict mais ne la publiez pas : elle identifie votre cluster.
5. Dans `.env` :

   ```dotenv
   QDRANT_URL=https://<cluster>.europe-west3-0.gcp.cloud.qdrant.io
   QDRANT_API_KEY=...
   EMBEDDING_INFERENCE=server
   ```

   `EMBEDDING_INFERENCE` vaut `server` par défaut lorsque `QDRANT_URL` est défini ; mettez
   `client` pour calculer les embeddings localement et n'utiliser le cluster que comme stockage.

## 3. Vérifier l'inférence gérée (*Cloud Inference*)

Onglet **Inference** du cluster : l'interrupteur **Enable Inference** doit être activé.

![Modèles d'inférence proposés sur le cluster gratuit](screenshots/04-qdrant-inference-models.png)

Modèles utilisés par le cours :

| Type | Modèle | Dimension | Rôle |
|---|---|---|---|
| Dense, multilingue | `intfloat/multilingual-e5-small` | 384 | Recherche sémantique (français, anglais, arabe…) |
| Creux | `qdrant/bm25` (option `language: french`) | — | Recherche lexicale (codes, références, numéros de pièces) |

Puis, depuis le dépôt :

```bash
uv run python scripts/ingest.py data/sample --recreate
uv run python scripts/ask.py "Quelle a été la cause de l'incident INC-2024-031 ?"
uv run python scripts/ask.py --mode sparse "INC-2024-031"
```

Attendu (sortie réelle) :

```text
store=Qdrant Cloud/Server collection=knowledge_base inference=server
indexed 11 chunks in 0.7s; collection size=11
...
  [1] rapport-incident-2024-031.md (score=9.3843)
timings_ms={'retrieval': 119, 'generation': 649} ...
```

### Mesures (même corpus, même question)

| | Embeddings locaux (FastEmbed) | Embeddings Qdrant Cloud |
|---|---|---|
| Mémoire max. de l'ingestion | ~990 Mo | **148 Mo** |
| Mémoire max. de `ask.py` | ~1 Go | **180 Mo** |
| Recherche hybride (réseau compris) | ~5 ms, processus chaud | 110–620 ms selon le réseau |
| Dépendances | `onnxruntime`, modèle de 466 Mo | aucune bibliothèque de ML |

C'est le compromis central du cours : **latence réseau contre empreinte mémoire**. Le mode
serveur permet de déployer l'application dans 512 Mo de RAM ([06-render.md](06-render.md)).

### Équivalence des deux modes (vérifiée)

`scripts/probes/embedding_parity.py` compare les vecteurs calculés localement et par le cluster :

```text
cloud vs local(raw text)        cosine = 0.987649
cloud vs local('passage: '+text) cosine = 1.000000
query score: cloud=0.849352 | local 'query: '=0.849352 'passage: '=0.870296 raw=0.857333
```

Les modèles E5 exigent les préfixes `passage: ` (documents) et `query: ` (questions). Qdrant Cloud
les ajoute **automatiquement** ; en local, `ragkit` les ajoute lui-même. Les deux modes
produisent donc exactement les mêmes vecteurs : on peut indexer avec l'un et interroger avec
l'autre. Oublier ces préfixes en local dégrade silencieusement la qualité, un piège classique.

## Limites du cluster gratuit

| Limite | Valeur | Source |
|---|---|---|
| Ressources | 1 nœud, 0,5 vCPU, 1 GiB RAM, 4 GiB disque | console (vérifié) |
| Nombre de clusters gratuits | un seul est nécessaire pour le cours (la console affiche « 1 of 10 clusters used ») | console |
| Inactivité | cluster **suspendu après 1 semaine** sans requête, **supprimé après 4 semaines** de suspension | documentation |
| Haute disponibilité, sauvegardes | non | documentation |
| Inférence | modèles marqués *Free* uniquement | console |

Ordre de grandeur : 1 GiB de RAM contient environ **500 000 vecteurs de dimension 384** (float32,
index HNSW compris) ; largement suffisant pour le cours.

**Point d'attention (non bloquant).** La console affiche *Free* pour `mixedbread-ai/mxbai-embed-large-v1`
et `prithivida/Splade_PP_en_v1`, alors que la
[documentation de Cloud Inference](https://qdrant.tech/documentation/cloud/inference/) les
présente comme payants. Le cours n'utilise que des modèles gratuits selon **les deux** sources
(`multilingual-e5-small`, `all-MiniLM-L6-v2`, `bm25`, `colbert-small`). En cas de doute, la
facturation apparaît dans *Billing* : aucun moyen de paiement n'étant enregistré, rien ne peut
être débité.

**Qdrant Server open source** (Docker) prend en charge l'inférence BM25 côté serveur mais **pas**
les modèles denses (`InferenceService URL not configured`) : avec Qdrant Server, utilisez
`EMBEDDING_INFERENCE=client` (c'est ce que fait `compose.yaml`).

## Erreurs fréquentes

| Symptôme | Cause | Solution |
|---|---|---|
| `401 Unauthorized` / `403 Forbidden` | Clé erronée, ou clé d'un autre cluster | Recréer la clé dans l'onglet *API Keys* du cluster |
| Délai d'attente, cluster injoignable après plusieurs jours | Cluster suspendu pour inactivité | Console → cluster → **Resume** (ou recréer le cluster et réindexer) |
| `Wrong input: … dimension` | Collection créée avec une autre dimension/modèle | `ingest.py --recreate` |
| `InferenceService URL not configured` | Inférence dense demandée à un Qdrant Server open source | `EMBEDDING_INFERENCE=client` |
| `Storage folder .qdrant is already accessed …` | Qdrant Local ouvert par deux processus | Un seul processus, ou Qdrant Server |
| Résultats BM25 médiocres en français | Langue non transmise | `BM25_LANGUAGE=french` (option `language` du modèle `qdrant/bm25`) |
