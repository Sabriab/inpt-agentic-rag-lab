# 05 — Streamlit Community Cloud (interface déployée)

| | |
|---|---|
| Rôle | Héberger gratuitement l'interface web Streamlit directement depuis GitHub |
| Obligatoire ? | **Optionnel** (démonstrations, séance 5). Le développement se fait en local avec `streamlit run` |
| Inscription | <https://share.streamlit.io/signup> |
| Coût | Gratuit, sans carte bancaire |
| Prérequis | Compte GitHub et dépôt *fork* ([02-github.md](02-github.md)), Groq ([03-groq.md](03-groq.md)), **Qdrant Cloud** indexé ([04-qdrant.md](04-qdrant.md)) |

## Pourquoi ?

C'est le moyen le plus court d'obtenir une URL publique pour une application Python :
`git push` déclenche le redéploiement, sans Dockerfile ni serveur à gérer.

L'application `apps/streamlit/streamlit_app.py` fonctionne selon **deux modes**, décidés
uniquement par la configuration :

| Mode | Configuration | Architecture |
|---|---|---|
| Autonome | `RAG_API_URL` absent : l'application importe `ragkit` et appelle directement Qdrant Cloud et Groq | **B** |
| Frontal | `RAG_API_URL=https://…onrender.com` (+ `API_KEY`) : l'application appelle l'API FastAPI | **C** |

Alternatives : Hugging Face Spaces (Streamlit, Gradio ou Docker), Render (Streamlit dans une
image Docker), Gradio, une interface React/Next.js appelant l'API.

## 1. Créer le compte

1. Ouvrir <https://share.streamlit.io/signup> → **Continue with GitHub**.
2. Autoriser l'application OAuth *Streamlit* (**Authorize streamlit**). Cette étape est faite par
   vous dans le navigateur ; elle peut demander une confirmation GitHub (mot de passe ou 2FA).
3. Compléter le profil demandé (nom, rôle), puis arriver sur le tableau de bord *My apps*.

> Streamlit demande l'accès aux dépôts **publics** par défaut. Le droit `repo` (dépôts privés)
> n'est nécessaire que pour déployer depuis un dépôt privé, et une seule application privée est
> autorisée par compte. Votre *fork* du dépôt du cours est public : aucun droit supplémentaire.

## 2. Déployer l'application

1. **Create app** (en haut à droite) → **Deploy a public app from GitHub**.
2. Remplir :

   | Champ | Valeur |
   |---|---|
   | Repository | `<votre-compte>/inpt-agentic-rag-lab` |
   | Branch | `main` |
   | Main file path | `apps/streamlit/streamlit_app.py` |
   | App URL (facultatif) | un sous-domaine libre, ex. `inpt-rag-<vos-initiales>` |

3. **Advanced settings** :
   - *Python version* : **3.12** (celle du projet ; la valeur par défaut peut différer).
   - *Secrets* : coller le contenu TOML ci-dessous, avec **vos** valeurs.

   ```toml
   LLM_BASE_URL = "https://api.groq.com/openai/v1"
   LLM_API_KEY = "gsk_..."
   LLM_MODEL = "openai/gpt-oss-20b"
   QDRANT_URL = "https://<cluster>.europe-west3-0.gcp.cloud.qdrant.io"
   QDRANT_API_KEY = "..."
   QDRANT_COLLECTION = "knowledge_base"
   # Facultatif : traces Langfuse (utilisez une clé "Application", voir 07-langfuse.md)
   LANGFUSE_PUBLIC_KEY = "pk-lf-..."
   LANGFUSE_SECRET_KEY = "sk-lf-..."
   LANGFUSE_BASE_URL = "https://cloud.langfuse.com"
   ```

   Ce format est du **TOML** : valeurs entre guillemets, contrairement à `.env`.
   L'application copie ces secrets dans les variables d'environnement au démarrage
   (`load_secrets_into_env()`) : le code reste identique en local et dans le cloud.

4. **Save**, puis **Deploy**. Le premier déploiement dure 2 à 4 minutes (installation des
   dépendances).

### Comment les dépendances sont installées

Streamlit Cloud cherche un fichier de dépendances **d'abord dans le dossier du point d'entrée**.
`apps/streamlit/requirements.txt` contient :

```text
.
httpx>=0.29.0
```

La ligne `.` installe le paquet `ragkit` depuis la racine du dépôt (`pyproject.toml`), **sans**
les extras lourds (`fastembed`, `onnxruntime`) : l'application utilise l'inférence de Qdrant Cloud.
Validé : le déploiement fonctionne tel quel.

## 3. Vérifier

1. L'application s'ouvre sur `https://<sous-domaine>.streamlit.app`.
2. Poser une question couverte par le corpus, par exemple
   *« Quelle est la puissance du compresseur AC55 ? »* → réponse citée (`[1]`) et sources affichées.
3. Poser une question hors corpus → l'application répond qu'elle ne sait pas (pas d'hallucination).
4. Si Langfuse est configuré : une trace `rag-answer` (spans `retrieve` puis génération) apparaît
   dans le projet ([07-langfuse.md](07-langfuse.md)).

![Application déployée sur Streamlit Community Cloud](screenshots/05-streamlit-app-deployed.png)

Résultats mesurés : recherche hybride ~620 ms (les serveurs Streamlit sont aux États-Unis, le
cluster Qdrant en Europe), génération Groq 350–520 ms.

### Mode frontal (architecture C)

Pour que la même interface appelle l'API déployée sur Render ([06-render.md](06-render.md)),
remplacer les secrets par :

```toml
RAG_API_URL = "https://<votre-service>.onrender.com"
API_KEY = "<la clé API de votre service>"
```

Les clés Groq, Qdrant et Langfuse ne sont alors **plus nécessaires côté interface** : elles ne
résident que dans le backend. Validé localement avec `RAG_API_URL` pointant vers Render.

Modifier les secrets : *My apps* → ⋮ → **Settings** → **Secrets** → *Save* (l'application
redémarre automatiquement).

## Limites (documentation officielle)

| Limite | Valeur |
|---|---|
| Ressources | CPU 0,078 à 2 cœurs, mémoire 690 Mo à 2,7 Go, stockage jusqu'à 50 Go (non garantis) |
| Mise en veille | après **12 h sans trafic** ; un visiteur clique sur *« Yes, get this app back up! »* |
| Applications privées | une seule ; les autres héritent de la visibilité **publique** du dépôt |
| Hébergement | États-Unis ; Debian ; versions de Python encore maintenues uniquement |
| Disque | éphémère : ne rien y stocker de durable (d'où Qdrant Cloud) |

**Point d'attention.** Une application publique est utilisable par n'importe qui et consomme
**votre** quota Groq (1 000 requêtes/jour pour `gpt-oss-20b`). Pour un usage prolongé : supprimer
l'application après la démonstration, la rendre privée (*Share* → inviter par e-mail), ou passer
au mode frontal avec une API protégée par clé.

## Erreurs fréquentes

| Symptôme | Cause | Solution |
|---|---|---|
| `AuthenticationError` / `401` à la première question | Secrets absents, mal nommés ou clé invalide (le code se rabat sur des valeurs par défaut, sans clé) | Settings → Secrets ; vérifier les noms exacts |
| `Invalid TOML` à l'enregistrement des secrets | Valeurs sans guillemets (format `.env` collé tel quel) | `CLE = "valeur"` |
| `ModuleNotFoundError: ragkit` | Mauvais *Main file path* : le `requirements.txt` du dossier n'est pas utilisé | `apps/streamlit/streamlit_app.py` |
| La réponse est toujours « Je ne sais pas » | Collection vide ou autre cluster | Lancer `scripts/ingest.py` avec le même `QDRANT_URL` |
| `InferenceService URL not configured` | `QDRANT_URL` pointe vers un Qdrant open source | Utiliser Qdrant Cloud |
| `429 Too Many Requests` | Quota Groq épuisé (application publique très sollicitée) | Attendre, rendre l'application privée |
| Le dépôt n'apparaît pas dans la liste | Droits OAuth / mauvais compte GitHub | Saisir l'URL du fichier GitHub ; vérifier le compte connecté |
| L'application ne se met pas à jour | Redéploiement limité (5 mises à jour/minute) ou erreur de build | ⋮ → **Reboot app** ; consulter *Manage app* → logs |
