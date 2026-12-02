# Todo API

API REST de gestion de tâches (todos), écrite en Python avec FastAPI et découpée en **deux microservices** :

| Service | Dossier | Port | Rôle |
|---|---|---|---|
| Service d'auth | `auth/` | 8001 | Connexion avec Google (OAuth 2, code d'autorisation + PKCE), émet un JWT signé RS256 avec la clé privée |
| Service de tâches | `src/` | 8000 | API des todos ; chaque requête doit porter un JWT valide, vérifié avec la clé publique |

Les deux services ne s'appellent jamais : le client récupère un jeton auprès du service d'auth et l'envoie au service de tâches.
Les données sont stockées en mémoire, donc elles sont perdues à chaque redémarrage.

## Structure

```
src/
├── auth/                # service d'auth (port 8001)
│   ├── main.py          # routes /login, /callback, /dev-login ; utilisateurs
│   ├── tokens.py        # signature des JWT (clé privée)
│   ├── config.py        # lecture de la configuration (préfixe AUTH_)
│   └── .env             # secrets Google, non versionné
├── src/                 # service de tâches (port 8000)
│   ├── main.py          # routes HTTP (FastAPI)
│   ├── api.py           # modèles Pydantic et logique métier (stockage en mémoire)
│   ├── security.py      # vérification des JWT (clé publique)
│   └── config.py        # configuration
├── keys/                # paire de clés RSA, non versionnée
├── Dockerfile           # image commune aux deux services
├── compose.yaml         # lance les deux services
├── .dockerignore        # ce qui n'entre pas dans l'image (venv, secrets, clés…)
├── pyproject.toml       # dépendances déclarées
├── uv.lock              # dépendances figées (source de vérité)
└── openapi.yaml         # contrat de l'API de tâches
```

## Prérequis

- **Docker** avec **Docker Compose v2** (`docker compose version` doit répondre).
- `openssl`, pour générer les clés.
- Un projet Google Cloud avec un client OAuth de type *Web application*.

Python et uv ne sont nécessaires que pour développer sans Docker ou pour modifier les dépendances.

## Configuration (une seule fois)

### 1. La paire de clés

Le service d'auth signe avec la clé privée, le service de tâches vérifie avec la clé publique. Depuis la racine du projet :

```bash
mkdir -p keys
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out keys/private.pem
openssl rsa -in keys/private.pem -pubout -out keys/public.pem
```

Les clés ne sont jamais copiées dans les images. `compose.yaml` monte **uniquement** `private.pem` dans le conteneur d'auth et **uniquement** `public.pem` dans le conteneur de tâches.

Si un fichier de clé manque au lancement, Docker crée un dossier vide à sa place et le service plante au démarrage : supprimez ce dossier, générez les clés, relancez.

### 2. Les secrets Google

Dans la console Google Cloud, déclarez l'URI de redirection `http://localhost:8001/callback`, puis créez `auth/.env` :

```
AUTH_GOOGLE_CLIENT_ID=xxxxx.apps.googleusercontent.com
AUTH_GOOGLE_CLIENT_SECRET=xxxxx
AUTH_GOOGLE_REDIRECT_URI=http://localhost:8001/callback
```

Compose transmet ce fichier au conteneur d'auth sous forme de variables d'environnement. Il est ignoré par git et par Docker.

## Lancement avec Docker

```bash
docker compose up --build        # construit les images et lance les deux services
docker compose up --build -d     # idem, en arrière-plan
docker compose logs -f auth      # suivre les logs d'un service
docker compose down              # arrêter
```

- Service d'auth : http://localhost:8001/docs
- Service de tâches : http://localhost:8000/docs

**Pendant le développement**, lancez plutôt :

```bash
docker compose watch
```

À chaque sauvegarde dans `auth/` ou `src/`, le code est recopié dans le conteneur concerné, qui redémarre. Une modification de `uv.lock` reconstruit l'image.

## Obtenir un jeton

Toutes les routes du service de tâches exigent l'en-tête `Authorization: Bearer <jeton>`.

- **Connexion Google** : ouvrez http://localhost:8001/login **dans le navigateur** (pas avec Swagger ni curl : le flow passe par des redirections). Après la connexion, `/callback` affiche un JSON contenant `access_token`.
- **Connexion factice**, pour les tests uniquement (route à supprimer avant le rendu) :

  ```bash
  TOKEN=$(curl -s "localhost:8001/dev-login?as=ana" | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
  ```

Dans Swagger (`localhost:8000/docs`), cliquez sur **Authorize** et collez le jeton seul, sans `Bearer`. Le jeton expire après 15 minutes.

### Routes du service d'auth

| Méthode | Route | Rôle |
|---|---|---|
| `GET` | `/login` | redirige vers la page de connexion Google |
| `GET` | `/callback` | retour de Google : vérifie `state`, échange le code, vérifie l'`id_token`, renvoie notre JWT |
| `GET` | `/dev-login?as=<nom>` | jeton de test sans Google (temporaire) |

## Modèle Todo

| Champ         | Type                                     | Remarque                     |
|---------------|------------------------------------------|------------------------------|
| `id`          | UUID                                     | généré par le serveur        |
| `owner_id`    | UUID                                     | `sub` du jeton du créateur, jamais lu dans la requête |
| `title`       | string (100 caractères max)              | obligatoire                  |
| `description` | string ou null                           |                              |
| `state`       | `"not done"`, `"in progress"`, `"done"`  | `"not done"` par défaut      |
| `tags`        | liste de strings                         | `[]` par défaut              |
| `created_at`  | datetime                                 | généré par le serveur        |

## Endpoints du service de tâches

| Méthode  | Route               | Rôle                                                  | Succès | Erreurs  |
|----------|---------------------|-------------------------------------------------------|--------|----------|
| `POST`   | `/todos`            | crée un todo, dont l'appelant devient le propriétaire | 201    | 401, 422 |
| `GET`    | `/todos`            | liste les todos de l'appelant, avec filtres `?tag=` et `?tags=a,b` | 200 | 401 |
| `GET`    | `/todos/search`     | recherche texte `?q=` dans le titre et la description des todos de l'appelant, et filtre `?tag=` | 200 | 401 |
| `GET`    | `/todos/{id}`       | renvoie un todo                                       | 200    | 401, 403, 404, 422 |
| `PATCH`  | `/todos/{id}`       | modification partielle (champs envoyés seulement)     | 200    | 401, 403, 404, 422 |
| `PUT`    | `/todos/{id}`       | remplacement complet (`title` obligatoire)            | 200    | 401, 403, 404, 422 |
| `DELETE` | `/todos/{id}`       | supprime un todo, la réponse n'a pas de corps         | 204    | 401, 403, 404, 422 |

Les codes d'erreur :
- **401** : jeton absent, expiré, mal signé, ou dont `iss` / `aud` ne correspondent pas. La réponse porte l'en-tête `WWW-Authenticate: Bearer`.
- **403** : le jeton est valide, mais le todo appartient à un autre utilisateur.
- **404** : aucun todo ne porte cet id.
- **422** : la requête est invalide (id qui n'est pas un UUID, `title` absent ou trop long, `state` inconnu, `null` sur `title`, `state` ou `tags` dans un PATCH).

### Règles d'accès

Le modèle est **RBAC + propriétaire** :
- rôle `user` : ne voit et ne modifie que ses propres todos ; les listes et la recherche ne renvoient que les siens ;
- rôle `admin` (claim `roles` du jeton) : voit et modifie tous les todos.

Le propriétaire vient toujours du `sub` du jeton signé, jamais de la requête : un `owner_id` envoyé dans le corps est ignoré, et un `PUT` conserve le propriétaire d'origine. Sur `/todos/{id}`, l'existence est vérifiée avant la propriété (404, puis 403).

`?tag=x` garde les todos qui ont le tag `x`. `?tags=a,b` garde ceux qui ont **tous** les tags listés.

### Exemples

```bash
AUTH="Authorization: Bearer $TOKEN"
curl -X POST localhost:8000/todos -H "$AUTH" -H 'content-type: application/json' \
     -d '{"title":"Courses","tags":["perso","urgent"]}'
curl "localhost:8000/todos?tags=perso,urgent" -H "$AUTH"
curl "localhost:8000/todos/search?q=cours" -H "$AUTH"
curl -X PATCH localhost:8000/todos/<id> -H "$AUTH" -H 'content-type: application/json' -d '{"state":"done"}'
curl -X DELETE localhost:8000/todos/<id> -H "$AUTH"
```

## Contrat OpenAPI

`openapi.yaml` est généré à partir du code. Si vous modifiez les routes, régénérez-le avec les services lancés :

```bash
curl -s localhost:8000/openapi.json | python3 -c "import sys,json,yaml; yaml.safe_dump(json.load(sys.stdin), sys.stdout, sort_keys=False, allow_unicode=True)" > openapi.yaml
```

Attention : cette commande écrase les réponses 404 et 204 qui ont été ajoutées à la main dans le fichier.

## Dépendances

Les dépendances sont déclarées dans `pyproject.toml` et figées dans `uv.lock`. L'image Docker les installe avec `uv sync --locked`, qui refuse de construire si le lock ne correspond plus à `pyproject.toml`. Il n'y a plus de `requirements.txt`.

Pour ajouter ou mettre à jour une dépendance :

```bash
uv add <paquet>               # met à jour pyproject.toml et uv.lock
docker compose up --build     # reconstruit les images
```

Committez toujours `pyproject.toml` et `uv.lock` ensemble.

## Développement sans Docker

Python 3.14 et uv sont requis. Depuis la racine du projet, dans deux terminaux :

```bash
uv sync
uv run fastapi dev auth/main.py --port 8001   # terminal 1
uv run fastapi dev src/main.py                # terminal 2
```

Les chemins des clés (`keys/…`) et du fichier `auth/.env` sont relatifs : lancez toujours depuis la racine du projet.
