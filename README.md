# inpt-agentic-rag-lab

Socle technique du cours **« Agents LLM et industrialisation des RAG »** (INPT, M2 Data & AI).
Le paquet `ragkit` est un RAG générique, indépendant du domaine et des fournisseurs :

- LLM : n'importe quelle API compatible OpenAI (Groq par défaut, `LLM_BASE_URL`).
- Recherche : Qdrant (Local embarqué, Server Docker ou Cloud), dense + BM25 + fusion hybride RRF.
- Embeddings : calculés localement (FastEmbed, CPU) ou par Qdrant Cloud Inference.
- Observabilité : Langfuse (optionnel).

## Démarrage rapide (100 % local, seule la génération est distante)

```bash
uv sync --all-extras              # installe les dépendances (verrouillées par uv.lock)
cp .env.example .env              # puis renseigner LLM_API_KEY (clé Groq)
uv run python scripts/ingest.py data/sample --recreate
uv run python scripts/ask.py "Que faire si la pompe affiche le code E-07 ?"
uv run pytest -q                  # tests hors ligne, sans clé
```

## Interfaces

| Commande | Rôle |
|---|---|
| `uv run uvicorn apps.api.main:app --reload` | API FastAPI (`/health`, `/search`, `/ask`) |
| `uv run streamlit run apps/streamlit/streamlit_app.py` | Interface de chat (autonome, ou cliente de l'API si `RAG_API_URL` est défini) |
| `docker compose up -d --build` | Pile locale : Qdrant Server + API (embeddings locaux) |
| `docker build -t ragkit-api .` | Image API légère (recherche et inférence distantes) |

## Structure

```text
src/ragkit/      config, documents (chunking), encoders, store (Qdrant), llm, rag
apps/api/        service FastAPI
apps/streamlit/  interface Streamlit (+ requirements.txt pour Streamlit Community Cloud)
scripts/         ingest.py, ask.py, probes/ (validations Groq, parité des embeddings)
data/sample/     petit corpus synthétique de démonstration
tests/           tests unitaires hors ligne (encodeur factice, Qdrant en mémoire)
docs/setup/      guide d'installation et de création des comptes
```

La configuration se fait uniquement par variables d'environnement : voir `.env.example`.
Ne jamais committer `.env`.
