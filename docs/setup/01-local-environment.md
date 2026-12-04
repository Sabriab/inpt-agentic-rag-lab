# 01 — Environnement local

**Obligatoire dès la séance 2.** Aucun compte n'est nécessaire pour cette étape, à part la clé
Groq ([03-groq.md](03-groq.md)) pour la génération.

## Ce dont vous avez besoin

| Outil | Rôle | Version validée | Obligatoire ? |
|---|---|---|---|
| Python | Langage du cours | 3.12.3 | Oui (3.11–3.13 conviennent ; 3.12 recommandé) |
| [uv](https://docs.astral.sh/uv/) | Gestion de Python, des environnements virtuels et des dépendances verrouillées | 0.13.7 | Oui |
| Git | Versionnement, récupération du dépôt | 2.43 | Oui |
| Éditeur | VS Code, PyCharm, … | — | Oui |
| Docker + Compose | Qdrant Server, image de l'API | Docker 29.1, Compose 2.40 | À partir de la séance 3 (voir [08-docker.md](08-docker.md)) |

Matériel : un portable ordinaire. **Aucun GPU n'est nécessaire.** Prévoir ~2 Go de RAM libre
pour le mode « embeddings locaux » et ~1,5 Go de disque (environnement Python + modèle
d'embedding).

> Validé sur Ubuntu 24.04 (x86_64, 8 cœurs, sans GPU). macOS et Windows sont pris en charge par
> uv, Python et Docker Desktop mais **n'ont pas été testés** pour ce guide. Sous Windows, l'usage
> de **WSL 2** (Ubuntu) est recommandé : c'est aussi le moteur de Docker Desktop.

### Pourquoi uv plutôt que pip/venv/conda ?

`uv` remplace `pip`, `venv`, `pip-tools` et `pyenv` par un seul outil, très rapide, et surtout
**reproductible** : le fichier `uv.lock` fige la version exacte de chaque dépendance pour tous les
étudiants, en local, dans la CI et dans l'image Docker. Alternatives : `pip` + `venv` +
`requirements.txt` (standard mais pas de verrouillage transitif natif), Poetry (verrouillage, plus
lent), conda (utile pour des dépendances non Python, inutile ici).

## 1. Installer uv

Linux / macOS / WSL :

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Windows (PowerShell, si vous n'utilisez pas WSL) :

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Rouvrez le terminal, puis vérifiez :

```bash
uv --version          # attendu : uv 0.13.x ou plus récent
git --version
```

Python n'a pas besoin d'être installé séparément : `uv` télécharge la version requise si elle
est absente.

## 2. Récupérer le dépôt

Pour les séances 2 à 4, un simple clone suffit :

```bash
git clone https://github.com/Sabriab/inpt-agentic-rag-lab.git
cd inpt-agentic-rag-lab
```

À partir de la séance 5 (déploiement), vous aurez besoin de **votre propre copie** sur GitHub :
voir [02-github.md](02-github.md).

## 3. Installer les dépendances

```bash
uv sync --all-extras
```

Résultat attendu : création de `.venv/` et installation de 88 paquets, dont
`qdrant-client`, `fastembed`, `openai`, `langfuse`, `fastapi`, `streamlit`, `pytest`.

Les *extras* permettent de n'installer que le nécessaire :

| Commande | Contenu | Usage |
|---|---|---|
| `uv sync` | cœur (`qdrant-client`, `openai`, `langfuse`, `python-dotenv`) | recherche et inférence distantes |
| `uv sync --extra local` | + FastEmbed (embeddings sur CPU, ONNX) | RAG entièrement local |
| `uv sync --extra api` | + FastAPI, Uvicorn | service HTTP |
| `uv sync --extra ui` | + Streamlit, httpx | interface |
| `uv sync --all-extras` | tout | poste de développement |

Vérification hors ligne (aucune clé requise) :

```bash
uv run pytest -q
```

Attendu : `11 passed`. Ces tests utilisent un encodeur factice et un Qdrant en mémoire.

## 4. Configurer `.env`

```bash
cp .env.example .env
```

Ouvrez `.env` et renseignez **uniquement** `LLM_API_KEY` (clé Groq, voir [03-groq.md](03-groq.md)).
Laissez `QDRANT_URL` vide : le RAG utilisera **Qdrant Local**, une base vectorielle embarquée
qui stocke ses fichiers dans `.qdrant/`, sans serveur ni compte.

Vérifiez que `.env` ne sera jamais commité :

```bash
git check-ignore -v .env      # attendu : .gitignore:…:.env	.env
```

Sous Linux/macOS, restreignez les droits du fichier : `chmod 600 .env`.

## 5. Premier RAG local

```bash
uv run python scripts/ingest.py data/sample --recreate
uv run python scripts/ask.py "Quelle a été la cause de l'incident INC-2024-031 ?"
```

Résultat attendu (le texte exact varie) :

```text
La puissance du compresseur AC‑55 est de **55 kW** [1].

  [1] compressor-ac55-datasheet.md (score=1.0)
  [2] procedure-consignation.md (score=0.5)
  [3] manuel-pompe-centrifuge-pc200.md (score=0.4)
  [4] faq-maintenance.md (score=0.3611)

timings_ms={'retrieval': 1137, 'generation': 601} usage={'prompt_tokens': 792, 'completion_tokens': 82, 'total_tokens': 874}
```

(Exemple pour la question « Quelle est la puissance du compresseur AC-55 ? ». Les scores du mode
hybride sont des scores de fusion RRF, pas des similarités cosinus.)

Au premier lancement, FastEmbed télécharge le modèle `intfloat/multilingual-e5-small`
(466 Mo). Par défaut, FastEmbed le place dans le répertoire temporaire du système
(`/tmp/fastembed_cache` sous Linux), **effacé au redémarrage** ; c'est pourquoi `.env.example`
définit `FASTEMBED_CACHE_PATH=.cache/fastembed` (dossier ignoré par Git).

Options utiles : `--mode dense|sparse|hybrid`, `-k 6`, `--json`.

### Mesures de référence (portable sans GPU)

| Étape | Temps | Mémoire maximale (RSS) |
|---|---|---|
| Ingestion de 5 documents (11 fragments), modèle en cache | 2,4 s | ~990 Mo |
| `ask.py` (chargement du modèle + recherche + génération) | 3,2–3,6 s | ~1 Go |
| Recherche seule, processus chaud | ~5 ms (dense 4 ms, BM25 0,4 ms) | — |

Commande utilisée pour mesurer : `/usr/bin/time -f "wall=%es maxrss=%MKB" uv run python scripts/ask.py "…"`.

La mémoire est dominée par le modèle d'embedding (ONNX Runtime). C'est la raison pour laquelle le
déploiement gratuit (512 Mo) délègue le calcul des embeddings à Qdrant Cloud
(voir [04-qdrant.md](04-qdrant.md) et [06-render.md](06-render.md)).

## 6. Interfaces locales

```bash
uv run uvicorn apps.api.main:app --reload          # http://localhost:8000/docs
uv run streamlit run apps/streamlit/streamlit_app.py  # http://localhost:8501
```

Tester l'API :

```bash
curl -s localhost:8000/health
curl -s -X POST localhost:8000/ask -H 'content-type: application/json' \
  -d '{"query":"Quelle est la puissance du compresseur AC-55 ?","k":4}'
```

`/health` indique aussi la mémoire consommée par le processus (`memory.rss_mb`).

## Erreurs fréquentes

| Symptôme | Cause | Solution |
|---|---|---|
| `uv: command not found` | Terminal non rechargé | Rouvrir le terminal ou `source ~/.bashrc` |
| `KeyError: 'LLM_API_KEY'` ou `401 Invalid API Key` | `.env` absent ou clé vide/erronée | Vérifier `.env` à la racine du dépôt |
| `RuntimeError: Storage folder .qdrant is already accessed by another instance of Qdrant client` | Qdrant Local n'accepte qu'**un seul processus** à la fois | Arrêter l'API/Streamlit avant de lancer `ingest.py`, ou passer à Qdrant Server ([08-docker.md](08-docker.md)) |
| Téléchargement du modèle très lent ou bloqué | Réseau filtré (Hugging Face) | Réessayer sur un autre réseau ; le cache est réutilisé ensuite |
| `ModuleNotFoundError: fastembed` | Extra `local` non installé | `uv sync --extra local` |

Voir aussi [troubleshooting.md](troubleshooting.md).
