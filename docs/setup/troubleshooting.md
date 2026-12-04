# Dépannage — index des erreurs fréquentes

Chaque guide contient un tableau d'erreurs détaillé. Cette page les regroupe par symptôme et
indique la démarche générale de diagnostic.

## Démarche de diagnostic

1. **Lire le message d'erreur complet** (dernière ligne de la trace Python, code HTTP).
2. **Isoler le composant** : configuration → Qdrant → LLM → déploiement.

   ```bash
   uv run pytest -q                                   # code et dépendances (sans réseau)
   uv run python scripts/ask.py --mode sparse "AC-55" # Qdrant + Groq
   curl -s localhost:8000/health                      # API : configuration effective et mémoire
   ```

3. **Vérifier la configuration effective** sans afficher les secrets :

   ```bash
   grep -o '^[A-Z_]*=' .env        # noms des variables définies
   ```

4. Consulter les traces Langfuse (étape lente ou en échec) et les logs de la plateforme
   (Render : *Logs* ; Streamlit : *Manage app*).

## Configuration et poste local

| Symptôme | Cause probable | Solution | Guide |
|---|---|---|---|
| `uv: command not found` | uv non installé ou PATH non rechargé | Réinstaller, ouvrir un nouveau terminal | [01](01-local-environment.md) |
| `ModuleNotFoundError: fastembed` | Extra `local` non installé | `uv sync --all-extras` | [01](01-local-environment.md) |
| `Storage folder .qdrant is already accessed by another instance of Qdrant client` | Qdrant Local ouvert par deux processus (API + script, deux notebooks) | Un seul processus, ou Qdrant Server / Cloud | [01](01-local-environment.md), [04](04-qdrant.md) |
| Premier appel lent (~1 s), suivants rapides | Chargement du modèle d'embeddings | Normal ; garder un processus chaud (API) | [01](01-local-environment.md) |
| Modèle retéléchargé après redémarrage | Cache FastEmbed dans `/tmp` | `FASTEMBED_CACHE_PATH=.cache/fastembed` | [01](01-local-environment.md) |
| Les variables de `.env` ne sont pas prises en compte | Script lancé depuis un autre dossier | Lancer depuis la racine du dépôt | [01](01-local-environment.md) |

## Fournisseurs (Groq, Qdrant, Langfuse)

| Symptôme | Cause probable | Solution | Guide |
|---|---|---|---|
| `401` / `AuthenticationError` (Groq) | Clé absente, révoquée ou mal copiée | Recréer la clé, vérifier `LLM_API_KEY` | [03](03-groq.md) |
| `429 Too Many Requests` (Groq) | Limite par minute ou par jour de l'organisation | Attendre (`retry-after`), réduire les appels, changer de modèle | [03](03-groq.md) |
| `model_decommissioned` / `model_not_found` | Modèle retiré du catalogue | `GET /openai/v1/models`, mettre à jour `LLM_MODEL` | [03](03-groq.md) |
| `401`/`403` (Qdrant Cloud) | Clé d'un autre cluster ou expirée | Nouvelle clé dans l'onglet *API Keys* du cluster | [04](04-qdrant.md) |
| Qdrant Cloud injoignable après une semaine | Cluster gratuit suspendu pour inactivité | Console → *Resume* ; réindexer s'il a été supprimé | [04](04-qdrant.md) |
| `InferenceService URL not configured` | Inférence dense demandée à Qdrant open source | `EMBEDDING_INFERENCE=client` | [04](04-qdrant.md) |
| Erreur de dimension de vecteur | Collection créée avec un autre modèle | `ingest.py --recreate` | [04](04-qdrant.md) |
| Aucune trace Langfuse | Clés absentes (traçage désactivé) ou mauvaise région | Vérifier les clés et `LANGFUSE_BASE_URL` | [07](07-langfuse.md) |
| `403` en lecture Langfuse | Clé *Application* (écriture seule) | Clé *Developer* en local | [07](07-langfuse.md) |

## Déploiement

| Symptôme | Cause probable | Solution | Guide |
|---|---|---|---|
| Render propose une offre payante | Instance *Starter* présélectionnée | Choisir **Free** | [06](06-render.md) |
| `Ran out of memory` (Render) | Modèle d'embeddings dans le conteneur | Qdrant Cloud + `EMBEDDING_INFERENCE=server` | [06](06-render.md) |
| Première requête Render ~1 min | Réveil après 15 min d'inactivité | Normal sur l'offre gratuite | [06](06-render.md) |
| `401` sur `/ask` | En-tête `X-API-Key` absent ou incorrect | Même valeur que `API_KEY` du service | [06](06-render.md) |
| `Invalid TOML` (Streamlit) | Secrets collés au format `.env` | `CLE = "valeur"` | [05](05-streamlit.md) |
| Application Streamlit endormie | 12 h sans visite | Bouton *Yes, get this app back up!* | [05](05-streamlit.md) |
| La CI échoue sur un fork | Actions non activées sur le fork | Onglet *Actions* → activer les workflows | [02](02-github.md) |
| `Permission denied (publickey)` / `403` au `git push` | Authentification GitHub absente ou jeton sans droit *Contents* | `gh auth login` ou jeton à grain fin | [02](02-github.md) |
| Conteneur tué, code 137 | Mémoire Docker insuffisante | ≥ 2 Go pour la pile locale | [08](08-docker.md) |

## Règles de sécurité en cas d'incident

- Une clé affichée dans un terminal partagé, une capture d'écran ou un commit doit être
  **révoquée immédiatement** puis recréée, même si le dépôt est privé : supprimer le commit ne
  suffit pas (l'historique et les forks la conservent).
- Ne jamais coller une clé dans un ticket, un forum ou une conversation avec un assistant IA.
- `.env`, `.env.*` (sauf `.env.example`) et `.streamlit/secrets.toml` sont ignorés par Git :
  vérifier avec `git status` avant chaque commit.
