# 07 — Langfuse (observabilité des applications LLM)

| | |
|---|---|
| Rôle | Tracer chaque requête (recherche, prompt, réponse, jetons, latence), évaluer, comparer des versions |
| Obligatoire ? | **Recommandé dès la séance 4** (évaluation), **requis en séance 7** (observabilité). L'application fonctionne sans |
| Inscription | <https://cloud.langfuse.com/auth/sign-up> (région UE) |
| Coût | Offre **Hobby** gratuite, sans carte bancaire |
| Variables `.env` | `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` |

## Pourquoi Langfuse ?

Un RAG qui « marche » en démonstration ne suffit pas : en production, il faut pouvoir répondre à
*pourquoi cette réponse est-elle fausse ?* (mauvais passages récupérés ou mauvaise génération ?),
*combien coûte une requête ?*, *quelle étape est lente ?*. Langfuse est open source (MIT),
auto-hébergeable, compatible OpenTelemetry, et s'intègre au code par un simple décorateur.

Dans `ragkit`, l'instrumentation tient en trois points :

- `@observe(name="rag-answer")` sur le pipeline et `@observe(name="retrieve", as_type="retriever")`
  sur la recherche (`src/ragkit/rag.py`) ;
- le client OpenAI instrumenté `langfuse.openai.OpenAI` (`src/ragkit/llm.py`), qui enregistre
  prompts, réponses, modèle et jetons (y compris les jetons de raisonnement) ;
- sans clés Langfuse, le traçage est désactivé (aucune erreur, aucun appel réseau).

Alternatives : Langfuse auto-hébergé (Docker Compose), Arize Phoenix (open source, local),
LangSmith (lié à LangChain, offre gratuite limitée), MLflow Tracing, OpenTelemetry + Jaeger/Grafana
Tempo (générique, sans fonctionnalités propres aux LLM), Weights & Biases Weave.

## 1. Créer le compte, l'organisation et le projet

1. Ouvrir <https://cloud.langfuse.com/auth/sign-up> → **Google**, **GitHub** ou e-mail.
   (`cloud.langfuse.com` = région UE ; `us.cloud.langfuse.com` = région US. Les comptes sont
   distincts : rester sur la même région partout.)
2. **New Organization** → nom : `inpt-agentic-rag` → offre **Hobby** (gratuite).
3. Ignorer l'invitation de membres (*Skip* / *Next*).
4. **New Project** → nom : `inpt-agentic-rag-lab` → **Create**.

## 2. Créer les clés API

Projet → **Settings** (roue dentée) → **API Keys** → **Create new API keys**.

![Création d'une clé API Langfuse](screenshots/07-langfuse-create-api-key.png)

Le formulaire propose un **nom**, une **expiration** et des **permissions** prédéfinies. Créer
deux paires de clés, selon le principe du moindre privilège :

| Nom | Permissions | Usage | Où la stocker |
|---|---|---|---|
| `dev-local` | **Developer** : tracer, lire les traces, créer des jeux de données et lancer des expériences depuis le SDK | Poste de travail, scripts d'évaluation (séance 4) | `.env` |
| `deployed-app` | **Application** : envoyer des traces et lire les prompts | Streamlit Cloud, Render | Secrets de la plateforme |

Les autres préréglages (*Full access*, *Viewer*, *Scores ingestion*) ne sont pas nécessaires.
Une clé déployée qui fuit ne permet ainsi ni de lire vos traces ni de modifier le projet.

La **Secret Key** (`sk-lf-…`) n'est affichée **qu'une seule fois** ; la Public Key (`pk-lf-…`)
reste visible.

![Liste des clés (valeurs masquées)](screenshots/07-langfuse-api-keys-list.png)

Dans `.env` :

```dotenv
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_BASE_URL=https://cloud.langfuse.com
```

## 3. Vérifier

```bash
uv run python scripts/ask.py "Quelle est la puissance du compresseur AC55 ?"
```

Puis, dans Langfuse : **Tracing → Traces** → une trace `rag-answer` apparaît (quelques secondes
de délai) avec l'arborescence :

```text
rag-answer             (SPAN)       question → réponse, sources
├── retrieve           (RETRIEVER)  requête, mode, passages et scores
└── OpenAI-generation  (GENERATION) modèle, prompt, réponse, jetons, latence
```

Vérification programmatique (API publique v2 ; l'ancienne route `/api/public/traces` v1 n'est plus
disponible) :

```bash
set -a; . ./.env; set +a
curl -s -u "$LANGFUSE_PUBLIC_KEY:$LANGFUSE_SECRET_KEY" \
     "$LANGFUSE_BASE_URL/api/public/v2/observations?limit=3" | python -m json.tool | head -40
```

Résultat réel : HTTP 200 et les trois observations `OpenAI-generation` (GENERATION),
`rag-answer` (SPAN), `retrieve` (RETRIEVER). Validé aussi depuis Streamlit Cloud et Render.

> Les scripts courts doivent vider le tampon avant de se terminer : `ragkit` appelle
> `get_client().flush()` (CLI et arrêt de l'API). Sans cela, les dernières traces peuvent être
> perdues.

## Limites de l'offre Hobby (documentation officielle)

| Limite | Valeur |
|---|---|
| Volume | **50 000 unités/mois** (une unité = une trace, une observation ou un score) |
| Accès aux données | 30 jours |
| Utilisateurs | 2 par organisation |
| Fonctionnalités | toutes (avec limites), support communautaire |

Ordre de grandeur : une question RAG produit 1 trace + 3 observations, soit ~4 unités :
environ **12 000 questions par mois**. Les campagnes d'évaluation (séance 4) doivent rester
mesurées (quelques dizaines de questions × quelques configurations).

Alternative sans limite de volume : Langfuse auto-hébergé (`docker compose`, plusieurs Go de RAM :
PostgreSQL, ClickHouse, Redis, MinIO). Trop lourd pour être imposé sur tous les postes, mais
c'est la voie standard en entreprise pour des données sensibles.

## Erreurs fréquentes

| Symptôme | Cause | Solution |
|---|---|---|
| Aucune trace n'apparaît, pas d'erreur | Clés absentes : traçage désactivé | Vérifier `.env` ; `/health` de l'API indique `"tracing": true` |
| `401 Unauthorized` dans les logs | Clés inversées, ou clés d'une autre région | `LANGFUSE_BASE_URL` = région du projet (UE ou US) |
| Traces incomplètes depuis un script court | Tampon non vidé | `get_client().flush()` avant la fin du processus |
| `410 Gone` sur `/api/public/traces` | API v1 retirée (vérifié) | `/api/public/v2/observations` |
| `403` en lecture des traces avec la clé déployée | Clé *Application* : lecture non autorisée (comportement voulu, vérifié) | Utiliser la clé *Developer* en local |
| Génération sans comptage de jetons | Client `openai` standard utilisé | Importer `OpenAI` depuis `langfuse.openai` |
