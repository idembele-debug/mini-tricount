# Mini-Tricount

Outil pour partager des dépenses dans un groupe (sortie, colocation, voyage). Chaque groupe a une devise. L’API calcule les soldes et propose les remboursements : qui doit combien, et à qui.

Le frontend ne conserve le JWT **qu’en mémoire**. Un rechargement de la page déconnecte l’utilisateur.

## Architecture

```text
mini-tricount/
├── backend/          API FastAPI
│   ├── app/
│   │   ├── main.py               app, CORS, en-têtes, santé
│   │   ├── api/routes/           auth, groups, expenses
│   │   ├── api/deps.py           JWT et appartenance au groupe
│   │   ├── schemas/              validation des payloads
│   │   ├── models/models.py      utilisateurs, groupes, dépenses
│   │   ├── services/balances.py  soldes et remboursements
│   │   └── core/                 config, base, hash, JWT HS256
│   └── tests/                    pytest (SQLite mémoire, sans PostgreSQL)
├── web/              interface React + TypeScript + Vite
│   └── src/
│       ├── main.tsx              point d’entrée
│       ├── App.tsx               session et navigation
│       ├── pages/                Auth, Groupes, Détail, Dépense, Profil
│       ├── hooks/                session, navigation, chargements
│       ├── services/api.ts       HTTP et jeton en mémoire
│       ├── utils/                montants, parts, validations
│       └── styles/               theme.css et app.css
└── docker-compose.yml            PostgreSQL 16 pour le développement
```

`web/src/main.tsx` ne contient que le montage React. `App.tsx` choisit la page. Les appels HTTP sont dans `services/api.ts`. Les règles de formulaire sont dans `utils/`.

## Endpoints

Préfixe local : `http://localhost:8000`. Sauf `/health` et l’inscription / la connexion, les routes exigent `Authorization: Bearer <jwt>`.

| Méthode | Chemin | Rôle |
| --- | --- | --- |
| GET | `/health` | Vérifie l’API et la base |
| POST | `/auth/register` | Crée un compte (`email`, `password`, `name`) → 201 |
| POST | `/auth/login` | Retourne `access_token` et `token_type` |
| GET | `/auth/me` | Profil de l’utilisateur connecté |
| GET | `/groups` | Groupes dont l’utilisateur est membre |
| POST | `/groups` | Crée un groupe (`name`, `currency` optionnelle, défaut `MAD`) → 201 |
| POST | `/groups/join` | Rejoint un groupe (`invite_code`) |
| GET | `/groups/{group_id}` | Détail, devise, membres |
| GET | `/groups/{group_id}/expenses` | Dépenses du groupe |
| POST | `/groups/{group_id}/expenses` | Ajoute une dépense et ses parts |
| DELETE | `/groups/{group_id}/expenses/{expense_id}` | Supprime (créateur ou admin) → 204 |
| GET | `/groups/{group_id}/balances` | Soldes nets et remboursements |

Devises acceptées : `MAD`, `EUR`, `USD`, `GBP`, `CHF`, `CAD`. Les montants sont des entiers en centimes. La somme des parts doit être égale au montant, chaque part est strictement positive, et chaque participant doit être membre du groupe.

En développement, la doc interactive est sur `/docs`. Elle est désactivée quand `ENVIRONMENT=production`.

Codes utiles : `401` jeton absent ou invalide, `403` accès à un groupe dont on n’est pas membre, `404` code d’invitation ou dépense inconnus, `409` email ou adhésion déjà existants, `422` payload refusé.

## Prérequis

- Python 3.11 ou plus récent
- Node.js 20 ou plus récent
- Docker, seulement si vous utilisez PostgreSQL

Les commandes ci-dessous partent de la racine du dépôt. Sous Windows, utilisez PowerShell. L’activation du virtualenv diffère ; le reste des commandes `python` et `npm` est le même.

## Installation

### macOS et Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt

cd web
npm install
cd ..
```

### Windows (PowerShell)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt

cd web
npm install
cd ..
```

Si l’activation est bloquée : `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

## Configuration

```bash
# macOS / Linux
cp backend/.env.example backend/.env
cp web/.env.example web/.env
```

```powershell
# Windows
Copy-Item backend\.env.example backend\.env
Copy-Item web\.env.example web\.env
```

Remplacez `JWT_SECRET_KEY` par une chaîne aléatoire d’au moins 32 caractères. La valeur d’exemple contient `remplace_moi` : elle est refusée si `ENVIRONMENT=production`. L’algorithme accepté est uniquement `HS256`.

`backend/.env` :

- `DATABASE_URL` : PostgreSQL, ou `sqlite:///./mini_tricount.db` sans Docker
- `CORS_ORIGINS` : origines du frontend, séparées par des virgules
- `ACCESS_TOKEN_EXPIRE_MINUTES` : durée du JWT (30 par défaut)

`web/.env` :

- `VITE_API_URL=http://127.0.0.1:8000` (en production, URL HTTPS de l'API Render)

### PostgreSQL

```bash
docker compose up -d
```

Le compte de développement est `tricount_user` / `dev_local_password_123`, base `mini_tricount`, port `5432`. Ce mot de passe ne doit pas servir en production. Le fichier `backend/docker/init-test-db.sql` crée aussi la base `mini_tricount_test` sur un volume neuf.

Au démarrage, l’API crée les tables manquantes. Si une table `groups` existait déjà sans colonne `currency`, cette colonne est ajoutée avec la valeur `MAD`.

### Déploiement gratuit : Vercel + Render + Neon

- Render : `render.yaml` configure l'API avec `rootDir: backend`, installation depuis `requirements.txt` et démarrage Uvicorn. Remplacez l'origine d'exemple de `CORS_ORIGINS` par l'URL exacte de votre site Vercel. Render génère `JWT_SECRET_KEY`.
- Neon : utilisez l'URL PostgreSQL fournie. Le backend convertit `postgresql://` en pilote `psycopg` et ajoute `sslmode=require` sur une base distante si l'option n'est pas déjà présente.
- Vercel : configurez `Root Directory: web`, `Build Command: npm run build`, `Output Directory: dist` et `VITE_API_URL=https://<votre-service>.onrender.com`. Avec `package-lock.json`, l'installation standard est `npm ci`.
- Les fichiers `backend/.env.example` et `web/.env.example` documentent les variables locales sans secrets de production.

## Lancement

Deux terminaux, virtualenv activé pour l’API.

```bash
# Terminal 1 — API sur http://localhost:8000
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```bash
# Terminal 2 — interface sur http://localhost:5173
cd web
npm run dev
```

Sous Windows, les mêmes commandes fonctionnent dans PowerShell une fois le virtualenv activé. `uvicorn` est disponible via `python -m uvicorn` si le script n’est pas dans le `PATH` :

```powershell
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## Tests et vérifications

Les tests backend n’ont pas besoin de PostgreSQL : ils forcent SQLite en mémoire.

```bash
# macOS / Linux / Windows, depuis la racine, virtualenv activé
cd backend
pytest
```

```bash
cd web
npx tsc --noEmit
npm run build
```

Audit des dépendances Python déclarées dans `backend/requirements.txt` :

```bash
pip-audit -r backend/requirements.txt
```

## Parcours à vérifier à la main

1. Inscription, puis connexion avec les mêmes identifiants.
2. Création d’un groupe en choisissant une devise, et jointure avec le code d’invitation depuis un second compte.
3. Ajout d’une dépense en parts égales, puis en montants libres dont la somme est égale au total.
4. Contrôle des soldes et de la phrase de remboursement.
5. Suppression de la dépense par son créateur, ou par l’admin du groupe. Un simple membre ne peut pas supprimer la dépense d’un autre.
6. Page Profil, puis déconnexion. Recharger la page doit aussi déconnecter, car le jeton n’est pas stocké dans le navigateur.

## Sécurité

- Mots de passe hashés avec Argon2id. La connexion ne révèle pas si l’email existe.
- JWT HS256, claim `type=access`, durée limitée. Un jeton `alg=none` est rejeté.
- Les schémas refusent les champs inconnus. Les montants négatifs, les parts incohérentes et les membres extérieurs sont rejetés.
- L’accès à un groupe, à ses dépenses et à ses soldes est réservé aux membres.
- Les erreurs inattendues répondent `500` avec un message générique, sans pile d’appel.
- Le jeton frontend vit dans une variable du module `services/api.ts`, jamais dans `localStorage` ni dans un cookie.

Points d’attention avant une mise en production : changer le secret JWT et le mot de passe PostgreSQL, servir l’API en HTTPS, restreindre `CORS_ORIGINS`, et ajouter une limite de tentatives sur `/auth/login` (absente dans cette version).
