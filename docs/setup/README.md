# Guide d'installation — Agents LLM et industrialisation des RAG

Ce guide prépare votre poste et vos comptes **progressivement**. Vous n'avez **pas** besoin de
créer tous les comptes avant la première séance pratique : chaque séance indique ce qu'elle
requiert.

Principes du cours :

- **Zéro dépense.** Tous les services utilisés ont une offre gratuite accessible avec un compte
  ordinaire, sans carte bancaire, sans offre étudiante et sans crédit académique.
  N'entrez **jamais** de moyen de paiement : si un service en demande un, arrêtez-vous et
  consultez [troubleshooting.md](troubleshooting.md).
- **Local d'abord.** Le RAG fonctionne entièrement sur un portable sans GPU ; seule la génération
  (LLM) est distante. Les services cloud sont introduits lorsqu'ils apportent une vraie valeur.
- **Indépendance vis-à-vis des fournisseurs.** Tout est configuré par variables
  d'environnement (`.env`). Changer de fournisseur LLM ou de base vectorielle ne demande aucune
  modification de code.
- **Docker est un outil, pas un prérequis.** Il est utilisé à partir de la séance 3 (Qdrant Server)
  et de la séance 5 (déploiement), avec des configurations fournies.

## Quels comptes et outils, à quelle séance ?

| Séance | Thème | Outils locaux | Comptes requis | Comptes optionnels |
|---|---|---|---|---|
| 1 | Fondamentaux (théorie) | — | — | — |
| 2 | RAG from scratch | Python 3.12, uv, Git, éditeur | **Groq** | GitHub |
| 3 | Ingestion avancée, recherche hybride | + Docker (recommandé) | Groq | **Qdrant Cloud** (ou Qdrant Server via Docker) |
| 4 | Évaluation, optimisation, sécurité | idem | Groq | **Langfuse** (recommandé) |
| 5 | API, conteneurs, cloud, CI/CD | + Docker | Groq, **GitHub**, **Qdrant Cloud** | **Render**, **Streamlit Community Cloud** |
| 6 | Function calling, LangGraph, RAG agentique | idem | Groq | Langfuse |
| 7 | Observabilité, résilience, mise en production | + Locust (via uv) | Groq, **Langfuse** | Render |

En gras : compte à créer au plus tard **avant** la séance concernée.

## Ordre de lecture

| Guide | Contenu | Obligatoire ? | Durée |
|---|---|---|---|
| [01-local-environment.md](01-local-environment.md) | Python, uv, Git, dépôt, `.env`, premier RAG local | Oui (séance 2) | 20 min |
| [03-groq.md](03-groq.md) | Clé API LLM (génération, outils, audio, vision) | Oui (séance 2) | 5 min |
| [02-github.md](02-github.md) | Compte, dépôt, GitHub Actions | Oui (séance 5) | 10 min |
| [04-qdrant.md](04-qdrant.md) | Cluster gratuit, inférence d'embeddings gérée | Recommandé (séance 3), requis (séance 5) | 10 min |
| [07-langfuse.md](07-langfuse.md) | Traces, coûts, latences | Recommandé (séance 4), requis (séance 7) | 5 min |
| [08-docker.md](08-docker.md) | Qdrant Server et image de l'API | Recommandé (séances 3 et 5) | 15 min |
| [05-streamlit.md](05-streamlit.md) | Déployer l'interface | Optionnel (séance 5) | 10 min |
| [06-render.md](06-render.md) | Déployer l'API FastAPI | Optionnel (séance 5) | 15 min |
| [troubleshooting.md](troubleshooting.md) | Erreurs fréquentes et solutions | — | — |

## Les trois architectures du cours

```text
A. Local + LLM distant          B. Streamlit autonome            C. Frontend / backend séparés
┌──────────────────────┐        ┌───────────────────────┐        ┌───────────┐  HTTP  ┌──────────────┐
│ scripts / API / UI   │        │ Streamlit Cloud       │        │ Streamlit │ ─────▶ │ FastAPI      │
│ ragkit               │        │  └─ ragkit in-process │        │ (UI)      │ X-API- │ (Render)     │
│ Qdrant Local (disque)│        └──────────┬────────────┘        └───────────┘  Key   │  └─ ragkit   │
│ FastEmbed (CPU)      │                   │                                         └──────┬───────┘
└─────────┬────────────┘          Qdrant Cloud (recherche + embeddings)            Qdrant Cloud
          │                       Groq (LLM)                                        Groq (LLM)
        Groq (LLM)
```

- **A** — séances 2 à 4 : tout est visible et mesurable sur le poste, aucun compte hormis Groq.
- **B** — démonstration rapide : un seul processus déployé, aucun backend à maintenir.
- **C** — séances 5 à 7 : architecture industrielle standard (API versionnée, authentification,
  observabilité, tests de charge, plusieurs clients possibles).

Mesures de référence (relevées lors de la validation, voir chaque guide) :

| | A. Local | B. Streamlit Cloud | C. FastAPI sur Render (gratuit) |
|---|---|---|---|
| Embeddings | FastEmbed local | Qdrant Cloud Inference | Qdrant Cloud Inference |
| Mémoire du processus | **~1 Go** (modèle d'embedding chargé) | non exposée par la plateforme | **~140 Mo** RSS / limite 512 Mo |
| Recherche hybride, k=4 (processus chaud) | ~5 ms (+1,1 s au premier appel : chargement du modèle) | ~620 ms (vue par l'application) | 0,31 s p50, 0,42 s p95 (50 requêtes, concurrence 5, vu du client) |
| Réponse complète (`ask`) | 3,2–3,6 s en CLI (dont chargement), 0,6–1 s de génération | ~1,2 s | 0,7–1,8 s |
| Démarrage à froid | — | réveil manuel après 12 h sans trafic | ~1 min après 15 min sans trafic (doc Render) |

## Conventions de sécurité

1. Les secrets sont uniquement dans `.env` (local), dans les *Secrets* de Streamlit, dans les
   *Environment Variables* de Render, ou dans les *Secrets* de GitHub Actions.
2. `.env` est ignoré par Git (`.gitignore`). Vérifiez avec `git check-ignore -v .env`.
3. Ne collez jamais une clé dans un chat, une issue, un commit, une capture d'écran ou un notebook
   partagé. Une clé exposée doit être **révoquée** puis recréée, pas seulement supprimée du fichier.
4. Une clé par usage : la clé « développeur » reste sur votre poste ; les plateformes de
   déploiement reçoivent des clés dédiées, révocables indépendamment.

Les captures d'écran de ce guide ont été anonymisées : les identifiants de compte et les secrets
sont masqués ou absents.
