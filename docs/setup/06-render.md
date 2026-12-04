# 06 — Render (déploiement de l'API FastAPI)

| | |
|---|---|
| Rôle | Héberger le backend FastAPI (image Docker) avec une URL HTTPS publique |
| Obligatoire ? | **Optionnel, séance 5** : cible de l'architecture C (frontend/backend séparés). Non requis avant |
| Inscription | <https://dashboard.render.com/register> |
| Coût | Instance **Free** : 0 $, sans carte bancaire (**attention : Render présélectionne une offre payante**) |
| Prérequis | Fork GitHub ([02-github.md](02-github.md)), Groq, **Qdrant Cloud** indexé ([04-qdrant.md](04-qdrant.md)) ; Langfuse facultatif |

## Pourquoi Render ?

Render construit l'image à partir du `Dockerfile` du dépôt et la redéploie à chaque `git push` :
c'est le modèle « PaaS à conteneurs » courant en entreprise (Cloud Run, Azure Container Apps,
App Runner, Heroku, Fly.io). L'offre gratuite suffit pour une API d'apprentissage, à condition de
ne pas exécuter de modèle d'embeddings dans le conteneur : **512 Mo de RAM et 0,1 CPU**. C'est
pourquoi le backend délègue les embeddings à Qdrant Cloud et la génération à Groq.

Alternatives : Hugging Face Spaces (Docker, 16 Go de RAM gratuits, mais orienté démonstration),
Koyeb, Google Cloud Run (offre gratuite généreuse mais **carte bancaire obligatoire**),
Fly.io (carte obligatoire), Railway (crédit d'essai limité), un VPS ou un serveur de l'école.

## 1. Créer le compte

1. <https://dashboard.render.com/register> → **GitHub** (recommandé) ou Google / e-mail.
2. Confirmer l'adresse e-mail si demandé, puis répondre au court questionnaire.
3. Un *workspace* personnel est créé automatiquement. **Ne saisir aucune carte bancaire.**

## 2. Connecter GitHub (accès limité au dépôt du cours)

1. **+ New** → **Web Service** → *Git Provider* : **GitHub** → **Configure account**
   (ou *Connect GitHub*).
2. GitHub affiche l'installation de l'application **Render** : choisir
   **Only select repositories** → `inpt-agentic-rag-lab` → **Install**.
   Render ne voit ainsi que ce dépôt (principe du moindre privilège). Cette étape peut demander
   une confirmation GitHub : elle est faite par vous.
3. Revenu sur Render, le dépôt apparaît dans la liste.

## 3. Créer le Web Service

1. Sélectionner `<votre-compte>/inpt-agentic-rag-lab` → **Connect**.
2. Remplir :

   | Champ | Valeur |
   |---|---|
   | Name | `inpt-rag-api` (devient `https://inpt-rag-api-xxxx.onrender.com` si le nom est pris) |
   | Language | **Docker** (détecté automatiquement grâce au `Dockerfile`) |
   | Branch | `main` |
   | Region | **Frankfurt (EU Central)**, la plus proche du Maroc et du cluster Qdrant |
   | Root Directory / Dockerfile Path | laisser vides (`./Dockerfile`) |

3. **Instance Type : cliquer sur `Free` (0 $/mois, 512 Mo, 0,1 CPU).**
   L'offre *Starter* (7 $/mois) est sélectionnée par défaut : vérifier visuellement que **Free**
   est encadrée avant de continuer.

   ![Sélection de l'instance Free](screenshots/06-render-free-instance.png)

4. **Environment Variables** → **Add from .env** → coller (format `.env`, sans guillemets) :

   ```dotenv
   LLM_BASE_URL=https://api.groq.com/openai/v1
   LLM_API_KEY=gsk_...
   LLM_MODEL=openai/gpt-oss-20b
   QDRANT_URL=https://<cluster>.europe-west3-0.gcp.cloud.qdrant.io
   QDRANT_API_KEY=...
   LANGFUSE_PUBLIC_KEY=pk-lf-...
   LANGFUSE_SECRET_KEY=sk-lf-...
   LANGFUSE_BASE_URL=https://cloud.langfuse.com
   API_KEY=<clé générée ci-dessous>
   ```

   - `API_KEY` protège `/search` et `/ask` (en-tête `X-API-Key`). L'URL étant publique, sans
     cette clé n'importe qui pourrait consommer votre quota Groq. La générer localement :

     ```bash
     python -c "import secrets; print(secrets.token_urlsafe(32))"
     ```

   - Pour Langfuse, utiliser une clé de type **Application** ([07-langfuse.md](07-langfuse.md)).
   - Ne pas définir `PORT` : Render l'injecte (10000) et le `Dockerfile` le lit
     (`--port ${PORT}`).

5. **Advanced** → *Health Check Path* : `/health`. Laisser *Auto-Deploy* activé
   (redéploiement à chaque commit sur `main`).
6. **Deploy Web Service**. Le build Docker prend 3 à 5 minutes ; les logs défilent en direct.
   Attendu à la fin : `Uvicorn running on http://0.0.0.0:10000` puis **Your service is live**.

## 4. Vérifier

```bash
export RENDER_URL=https://inpt-rag-api.onrender.com     # votre URL
export API_KEY=...                                      # la même valeur que sur Render

curl -s $RENDER_URL/health | python -m json.tool
curl -s -o /dev/null -w '%{http_code}\n' -X POST $RENDER_URL/ask \
     -H 'Content-Type: application/json' -d '{"query":"test"}'          # attendu : 401
curl -s -X POST $RENDER_URL/ask -H "X-API-Key: $API_KEY" \
     -H 'Content-Type: application/json' \
     -d '{"query":"Quelle est la puissance du compresseur AC55 ?"}' | python -m json.tool
```

Attendu : `/health` → `"status": "ok"`, `"vector_store": "remote"`,
`"embedding_inference": "server"` et un bloc `memory` ; `/ask` sans clé → `401` ; avec la clé →
une réponse citée (`55 kW [1]`).

### Mesures réelles (instance Free, Francfort)

| Mesure | Résultat |
|---|---|
| Image Docker (extra `api` uniquement) | 499 Mo |
| Démarrage d'Uvicorn après déploiement | ~26 s |
| Mémoire au repos (`/health`) | RSS 136 Mo, cgroup 119 Mo **sur 512 Mo** |
| `/ask` (recherche + génération) | 0,7 à 1,8 s |
| 50 requêtes `/search`, 5 en parallèle | 100 % de succès, p50 0,31 s, p95 0,42 s, max 0,64 s |
| Mémoire après la rafale | RSS 145 Mo |
| Réveil après mise en veille (*cold start*) | ~1 min selon la documentation Render (non mesuré) |

**Conclusion : 512 Mo sont largement suffisants** (moins de 30 % utilisés) sans aucune
optimisation particulière, dès lors que les embeddings sont calculés par Qdrant Cloud. À l'inverse,
charger FastEmbed dans le conteneur consomme ~890 Mo (mesuré avec Docker Compose) : l'instance
gratuite serait tuée (*out of memory*). Ce n'est pas un contournement mais une architecture
standard : services d'inférence séparés, backend sans état.

## Limites de l'instance gratuite (documentation officielle)

| Limite | Conséquence |
|---|---|
| Mise en veille après **15 min sans trafic entrant** | la requête suivante attend le redémarrage (voir *cold start*) |
| 750 heures d'instance gratuites par mois et par workspace | suffisant pour un service actif en continu |
| Disque **éphémère**, pas de disque persistant | aucun état local : vecteurs dans Qdrant Cloud, traces dans Langfuse |
| Pas de SSH, de *one-off jobs* ni de *pre-deploy command* | l'ingestion se lance depuis le poste ou la CI, pas depuis Render |
| 0,1 CPU | latence dominée par le réseau et Groq ; pas de calcul lourd dans le conteneur |
| Bande passante et minutes de build mensuelles limitées | sans moyen de paiement, un dépassement **suspend** les services (ou les builds) jusqu'au mois suivant : aucun débit possible |
| Trafic sortant « anormalement élevé » | Render peut suspendre le service ; un RAG d'apprentissage en est très loin |

Ne pas maintenir artificiellement le service éveillé (*ping* périodique) : c'est contraire à
l'esprit de l'offre et masque un vrai sujet d'ingénierie (démarrage à froid) étudié en séance 7.

## Erreurs fréquentes

| Symptôme | Cause | Solution |
|---|---|---|
| Écran de paiement / offre Starter facturée | Instance par défaut non modifiée | Choisir **Free** ; *Settings → Instance Type* sur un service existant |
| Le dépôt n'apparaît pas | Application GitHub Render limitée à d'autres dépôts | GitHub → *Settings → Applications → Render → Configure* → ajouter le dépôt |
| `No open ports detected` / déploiement bloqué | Application écoutant sur un port fixe | Utiliser `${PORT}` (déjà le cas dans le `Dockerfile`) |
| `Ran out of memory (used over 512MB)` | Modèle d'embeddings chargé dans le conteneur | `QDRANT_URL` vers Qdrant Cloud, `EMBEDDING_INFERENCE=server` |
| `401` sur `/ask` | En-tête `X-API-Key` absent ou différent | Même valeur que la variable `API_KEY` du service |
| Première requête de ~1 min, puis rapide | Réveil après veille | Normal sur l'offre gratuite |
| Réponses vides / « Je ne sais pas » | Collection Qdrant vide | `scripts/ingest.py` en local avec le même `QDRANT_URL` |
| Health check en échec | Variables manquantes (exception au démarrage) | Onglet **Logs** ; vérifier *Environment* |
