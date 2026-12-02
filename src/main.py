from typing import Optional

from fastapi import FastAPI, HTTPException, Response, status, Depends
from src.api import Todo, TodoCreate, TodoUpdate, create_todo, get_todos, todos_db, delete_todo, get_todo, update_todo, replace_todo
from uuid import UUID
from src.config import Settings
from src.security import get_current_user


settings = Settings()
app = FastAPI(title=settings.app_name, dependencies=[Depends(get_current_user)])


# ---------- Modèle d'autorisation : RBAC + propriétaire ----------
# - rôle "user"  : n'agit que sur ses propres tâches
# - rôle "admin" : agit sur toutes les tâches
# Le propriétaire vient toujours du jeton (claim "sub"), jamais de la requête.

def is_admin(user: dict) -> bool:
    return "admin" in user.get("roles", [])


def owner_filter(user: dict) -> Optional[UUID]:
    """Propriétaire à utiliser pour filtrer les listes (None = pas de filtre, pour l'admin)."""
    return None if is_admin(user) else UUID(user["sub"])


def get_owned_todo(todo_id: UUID, user: dict) -> Todo:
    """404 si la tâche n'existe pas, 403 si elle appartient à quelqu'un d'autre."""
    todo = get_todo(todo_id)
    if not todo:
        raise HTTPException(status_code=404, detail="Todo non trouvé")
    if not is_admin(user) and todo.owner_id != UUID(user["sub"]):
        raise HTTPException(status_code=403, detail="Cette tâche ne vous appartient pas")
    return todo


@app.post("/todos", status_code=status.HTTP_201_CREATED)
def create_todo_endpoint(todo: TodoCreate, user: dict = Depends(get_current_user)):
    return create_todo(todo, user["sub"])

@app.get("/todos")
def list_todos(tag: Optional[str] = None, tags: Optional[str] = None, user: dict = Depends(get_current_user)):
    tag_list = tags.split(',') if tags else None
    return get_todos(tag=tag, tags=tag_list, owner_id=owner_filter(user))

@app.get("/todos/search")
def search_todos(q: Optional[str] = None, tag: Optional[str] = None, user: dict = Depends(get_current_user)):
    results = get_todos(owner_id=owner_filter(user))
    if q:
        q_lower = q.lower()
        results = [t for t in results
                   if q_lower in t.title.lower()
                   or (t.description and q_lower in t.description.lower())]
    if tag:
        results = [t for t in results if tag in t.tags]
    return results

@app.get("/todos/{todo_id}")
def get_todo_endpoint(todo_id: UUID, user: dict = Depends(get_current_user)):
    return get_owned_todo(todo_id, user)

@app.delete("/todos/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_todo_endpoint(todo_id: UUID, user: dict = Depends(get_current_user)):
    get_owned_todo(todo_id, user)
    delete_todo(todo_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

@app.patch("/todos/{todo_id}")
def patch_todo_endpoint(todo_id: UUID, todo_data: TodoUpdate, user: dict = Depends(get_current_user)):
    get_owned_todo(todo_id, user)
    return update_todo(todo_id, todo_data)

@app.put("/todos/{todo_id}")
def put_todo_endpoint(todo_id: UUID, todo_data: TodoCreate, user: dict = Depends(get_current_user)):  # PUT = remplacement complet -> objet complet exigé
    get_owned_todo(todo_id, user)
    return replace_todo(todo_id, todo_data)
