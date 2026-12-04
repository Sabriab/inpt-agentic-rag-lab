# 03 — Groq (inférence LLM)

| | |
|---|---|
| Rôle | Génération (LLM), appel d'outils, sorties structurées, vision, transcription audio |
| Obligatoire ? | **Oui, dès la séance 2** |
| Inscription | <https://console.groq.com/> |
| Coût | Offre gratuite (*Free tier*), sans carte bancaire |
| Variables `.env` | `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` |

## Pourquoi Groq ?

- **API compatible OpenAI** : le code utilise le client officiel `openai` avec
  `base_url=https://api.groq.com/openai/v1`. Passer à OpenAI, Mistral, Together, un vLLM ou un
  Ollama local ne demande que de changer `LLM_BASE_URL`, `LLM_API_KEY` et `LLM_MODEL`.
- **Gratuit et rapide** : modèles ouverts récents servis sur matériel dédié (réponses en
  0,3–1 s dans nos mesures).
- **Toutes les capacités du cours** sous une seule clé : chat, *function calling*, sorties JSON
  strictes, vision, transcription (Whisper) et modèles de filtrage (*prompt guard*).

Alternatives : Google AI Studio (Gemini, offre gratuite), Mistral La Plateforme (offre
« Experiment »), OpenRouter (modèles `:free`), Cerebras, Hugging Face Inference Providers, ou
**Ollama en local** (aucun compte, mais lent sans GPU : à réserver aux petits modèles).

## 1. Créer le compte

1. Ouvrir <https://console.groq.com/> → **Sign up** (e-mail, Google ou GitHub).
2. Valider l'adresse e-mail si demandé, accepter les conditions.
3. Aucune information de paiement n'est demandée. La page *Settings → Billing* propose un
   passage au plan *Developer* payant : **ne pas l'activer**.

## 2. Créer la clé API

1. Menu **API Keys** (<https://console.groq.com/keys>) → **Create API Key**.
2. *Display Name* : `inpt-agentic-rag` ; *Expiration* : à votre convenance (par exemple la fin du
   semestre).
3. **Submit**, puis copier la clé (`gsk_…`) : elle ne sera **plus jamais affichée**.

![Création d'une clé API Groq](screenshots/03-groq-create-api-key.png)

![Liste des clés (aucune valeur de clé visible)](screenshots/03-groq-api-keys-list.png)

4. Dans `.env` :

   ```dotenv
   LLM_BASE_URL=https://api.groq.com/openai/v1
   LLM_API_KEY=gsk_...
   LLM_MODEL=openai/gpt-oss-20b
   ```

## 3. Vérifier

```bash
uv run python scripts/ask.py "Quelle est la puissance du compresseur AC-55 ?"
```

Puis la validation complète des capacités utilisées dans le cours :

```bash
mkdir -p .cache/probes
curl -sL -o .cache/probes/Fr-Paris.ogg \
  "https://commons.wikimedia.org/wiki/Special:FilePath/Fr-Paris.ogg"
uv run python scripts/probes/groq_capabilities.py
```

Résultats obtenus lors de la validation :

| Capacité | Modèle | Résultat | Latence |
|---|---|---|---|
| Appel d'outils (*function calling*) | `openai/gpt-oss-20b` | Appel `get_equipment_status` avec arguments JSON valides | 0,7 s |
| Sortie structurée stricte (`json_schema`, `strict: true`) | `openai/gpt-oss-20b` | JSON conforme au schéma | 0,6 s |
| Vision | `qwen/qwen3.8-27b` | Lecture correcte d'un schéma « T-01 → F-3 → P-104 » | ~1–2 s |
| Transcription | `whisper-large-v3-turbo` | « Paris », langue détectée : français | < 1 s |
| Synthèse vocale (optionnelle) | `canopylabs/orpheus-v1-english` | **Échec 400** tant que les conditions du modèle n'ont pas été acceptées dans la console | — |

La synthèse vocale n'est pas utilisée par le cours. Pour l'activer, ouvrez le modèle dans le
*Playground* de la console et acceptez ses conditions d'utilisation.

## Modèles disponibles (liste obtenue par `GET /openai/v1/models` sur un compte gratuit)

| Modèle | Contexte | Usage dans le cours |
|---|---|---|
| `openai/gpt-oss-20b` | 131 072 | **Modèle par défaut** : RAG, outils, JSON strict |
| `openai/gpt-oss-120b` | 131 072 | Modèle plus fort, comparaisons qualité/latence |
| `qwen/qwen3.8-27b` | 131 072 | Vision (schémas, documents scannés) |
| `whisper-large-v3-turbo`, `whisper-large-v3` | — | Transcription audio |
| `meta-llama/llama-prompt-guard-2-22m` / `-86m` | 512 | Détection d'injection de prompt (séance 4) |
| `openai/gpt-oss-safeguard-20b` | 131 072 | Modération selon une politique |
| `allam-2-7b`, `canopylabs/orpheus-*` | — | Non utilisés |

Le catalogue évolue : vérifiez avant chaque séance sur <https://console.groq.com/docs/models>.
Les modèles `gpt-oss` sont des modèles **à raisonnement** : une partie des jetons de sortie
(`reasoning_tokens`) est consommée avant la réponse, ce qui compte dans les quotas.

## Limites du plan gratuit (console *Settings → Limits* et <https://console.groq.com/docs/rate-limits>)

| Modèle | Requêtes/min | Requêtes/jour | Jetons/min | Jetons/jour |
|---|---|---|---|---|
| `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `qwen/qwen3.8-27b` | 30 | 1 000 | 8 000 | 200 000 |
| `meta-llama/llama-prompt-guard-2-*` | 30 | 14 400 | 15 000 | 500 000 |
| `whisper-large-v3(-turbo)` | 20 | 2 000 | — | 7 200 s audio/h, 28 800 s/jour ; fichiers ≤ 25 Mo |

Les en-têtes de chaque réponse confirment les limites effectives (`x-ratelimit-limit-requests: 1000`,
`x-ratelimit-limit-tokens: 8000`, …). Conséquences pratiques :

- Une question RAG coûte ~800–1 200 jetons : **8 000 jetons/min ≈ 6 à 8 questions par minute**.
  Une évaluation sur 100 questions doit donc être **cadencée** (pause, *retry* avec *backoff* sur
  HTTP 429) : c'est un sujet de la séance 4, pas un contournement.
- Les quotas sont **par organisation** : chaque étudiant doit avoir **son propre compte**.
- Une application publique déployée consomme **votre** quota : protégez-la
  (clé d'API sur l'API, partage restreint sur Streamlit).

## Erreurs fréquentes

| Symptôme | Cause | Solution |
|---|---|---|
| `401 Invalid API Key` | Clé erronée, révoquée ou espaces parasites | Recréer la clé, vérifier `.env` |
| `429 Rate limit reached … tokens per minute (TPM)` | Quota de jetons/minute dépassé | Attendre (`retry-after`), réduire `k` ou la taille des fragments, cadencer les évaluations |
| `404 model_not_found` / `model_decommissioned` | Modèle retiré du catalogue | Choisir un modèle listé par `GET /models` |
| `400 … requires terms acceptance` | Modèle soumis à conditions (Orpheus) | Accepter les conditions dans le *Playground* |
| `400` sur la transcription | Fichier > 25 Mo ou format non pris en charge | Formats : flac, mp3, mp4, mpeg, mpga, m4a, ogg, wav, webm |
