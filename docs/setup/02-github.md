# 02 — GitHub

| | |
|---|---|
| Rôle | Hébergement du code, intégration continue (GitHub Actions), source des déploiements Render et Streamlit |
| Obligatoire ? | **Séance 5** (déploiement, CI/CD). Optionnel avant : un simple `git clone` suffit |
| Inscription | <https://github.com/signup> |
| Coût | Gratuit (plan *Free*). Aucune carte requise |

## Pourquoi GitHub ?

C'est la plateforme de référence de l'industrie et la seule source Git prise en charge
nativement à la fois par **Streamlit Community Cloud** (GitHub uniquement) et par **Render**
(GitHub, GitLab, Bitbucket). GitHub Actions fournit la CI sans service supplémentaire.

Alternatives : GitLab (CI intégrée très complète, mais non pris en charge par Streamlit Cloud),
Bitbucket, Gitea/Forgejo auto-hébergés.

## 1. Créer le compte

1. Ouvrir <https://github.com/signup>.
2. Saisir une adresse e-mail, un mot de passe et un nom d'utilisateur (ou *Continue with Google*).
3. Résoudre la vérification anti-robot, puis saisir le code reçu par e-mail.
4. Choisir le plan **Free** si la question est posée. Ignorer les essais *Copilot* ou *Team*.
5. Recommandé : activer l'authentification à deux facteurs
   (*Settings → Password and authentication → Two-factor authentication*).

## 2. Obtenir votre copie du dépôt

Les plateformes de déploiement exigent que vous soyez **administrateur** du dépôt déployé. Vous
devez donc travailler dans **votre propre dépôt**, pas dans celui de l'enseignant.

Option recommandée — *fork* :

1. Ouvrir <https://github.com/Sabriab/inpt-agentic-rag-lab>.
2. Cliquer sur **Fork** → *Owner* : votre compte → *Repository name* : `inpt-agentic-rag-lab` →
   **Create fork**.
3. Dans votre fork, onglet **Actions** : cliquer sur
   **I understand my workflows, go ahead and enable them**. Les workflows sont désactivés par
   défaut sur un fork.
4. Cloner votre fork :

   ```bash
   git clone https://github.com/<votre-utilisateur>/inpt-agentic-rag-lab.git
   ```

   Si vous aviez déjà cloné le dépôt de l'enseignant, repointez simplement le dépôt local :

   ```bash
   git remote rename origin upstream
   git remote add origin https://github.com/<votre-utilisateur>/inpt-agentic-rag-lab.git
   git push -u origin main
   ```

Dépôt **public ou privé ?** Gardez le dépôt **public** pour ce cours :

- Streamlit Community Cloud ne demande alors que des droits limités sur votre compte GitHub.
  Pour un dépôt privé, il exige la permission OAuth `repo`, qui donne accès en lecture/écriture
  à **tous** vos dépôts privés, et vous limite à **une seule** application privée.
- GitHub Actions est illimité pour les dépôts publics (2 000 minutes/mois pour les dépôts
  privés du plan Free).
- **Conséquence : aucun secret ne doit jamais être commité.** `.env` est ignoré par Git ; les
  secrets de déploiement sont saisis dans les interfaces de Render et Streamlit.

## 3. Configurer Git localement

```bash
git config --global user.name "Votre Nom"
git config --global user.email "<id>+<utilisateur>@users.noreply.github.com"
```

L'adresse `noreply` (visible dans *Settings → Emails*, option *Keep my email addresses private*)
évite de publier votre e-mail personnel dans l'historique Git.

## 4. S'authentifier pour `git push`

GitHub n'accepte plus les mots de passe pour Git en HTTPS. Choisissez **une** méthode :

| Méthode | Quand l'utiliser |
|---|---|
| [GitHub CLI](https://cli.github.com/) : `gh auth login` | Le plus simple sur un poste personnel |
| Clé SSH | Standard, aucun jeton à renouveler |
| **Jeton à portée fine** (*fine-grained personal access token*) | Accès limité à **un seul** dépôt ; adapté aux machines partagées et aux scripts |

Création d'un jeton à portée fine (méthode utilisée et validée pour ce guide) :

1. *Settings* (avatar en haut à droite) → **Developer settings** → **Personal access tokens** →
   **Fine-grained tokens** → **Generate new token**.
2. *Token name* : `inpt-agentic-rag-lab` ; *Expiration* : 90 jours (ou la fin du semestre).
3. *Repository access* : **Only select repositories** → sélectionner `inpt-agentic-rag-lab`.
4. *Permissions* → **Add permissions** :
   - **Contents** : *Read and write* (pousser des commits) ;
   - **Workflows** : *Read and write* (indispensable pour pousser une modification de
     `.github/workflows/`) ;
   - **Actions** : *Read-only* (consulter les exécutions de la CI) ;
   - *Metadata* : *Read-only* (ajoutée automatiquement).
5. **Generate token**, puis copier immédiatement le jeton (`github_pat_…`) : il ne sera plus
   affiché.

![Jeton à portée fine limité à un dépôt](screenshots/02-github-fine-grained-token.png)

Utilisation : au premier `git push`, saisir votre nom d'utilisateur et **le jeton comme mot de
passe**. Pour ne pas le ressaisir, utilisez le gestionnaire d'identifiants de votre système
(`git config --global credential.helper store` le stocke **en clair** dans `~/.git-credentials` :
à éviter sur une machine partagée). Ne placez jamais le jeton dans `.env` : ce fichier est
transmis aux conteneurs par Docker Compose.

## 5. GitHub Actions (CI)

Le dépôt contient `.github/workflows/ci.yml`, exécuté à chaque `push` et `pull request` :

| Job | Étapes | Durée mesurée |
|---|---|---|
| `test` | `uv sync --locked --extra api`, `pytest -q` (hors ligne, sans secret) | ~16 s |
| `docker` | `docker build`, démarrage du conteneur, `curl /health` | ~33 s |

La CI n'utilise **aucun secret** : les tests reposent sur un encodeur factice et un Qdrant en
mémoire. Si vous ajoutez plus tard des tests d'intégration nécessitant des clés, utilisez
*Settings → Secrets and variables → Actions → New repository secret* et `${{ secrets.NOM }}`
dans le workflow ; les secrets ne sont pas transmis aux workflows déclenchés depuis des forks.

Vérification : onglet **Actions** du dépôt → dernière exécution **CI** → deux coches vertes.

## Erreurs fréquentes

| Symptôme | Cause | Solution |
|---|---|---|
| `remote: Permission to … denied` / `403` | Jeton sans *Contents: Read and write*, ou limité à un autre dépôt | Modifier le jeton (*Edit*) ou en créer un nouveau |
| `refusing to allow a Personal Access Token to create or update workflow … without workflow scope` | Permission **Workflows** manquante | Ajouter *Workflows: Read and write* |
| `Unable to resolve action astral-sh/setup-uv@v10` | Cette action ne publie pas d'étiquette majeure flottante | Utiliser une version exacte, par exemple `@v10.4.2` |
| La CI ne se lance pas sur le fork | Actions désactivées par défaut sur les forks | Onglet Actions → activer les workflows |
| `Support for password authentication was removed` | Mot de passe GitHub utilisé pour Git | Utiliser un jeton, SSH ou `gh auth login` |

## Limites du plan gratuit (vérifiées dans la documentation GitHub)

- Dépôts publics et privés illimités.
- Actions : minutes illimitées pour les dépôts publics sur les exécuteurs standard ; 2 000 min/mois
  et 500 Mo de stockage d'artefacts pour les dépôts privés.
- Jetons à portée fine : expiration maximale configurable, accès limité aux dépôts choisis.
