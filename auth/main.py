from fastapi import FastAPI, Query
from pydantic import BaseModel, Field
from uuid import UUID, uuid4
from auth.tokens import issue_token
from auth.config import Settings

settings = Settings()
app = FastAPI(title="Auth service")


class User(BaseModel):
    id : UUID
    name: str = Field(...,max_length=100)
    roles: list[str] = Field(default=["user"])

users: dict[str, User] = {}


def find_or_create(name: str) -> User:
    if not name in users.keys():
        user = User(id=uuid4(), name=name, roles=["user"])
        users.setdefault(name, user)
    
    return users[name]
    
@app.get("/dev-login")
def dev_login(as_: str = Query(..., alias="as")):
    user = find_or_create(as_)
    token = issue_token(user)
    return {"access_token": token, "token_type": "Bearer", "expires_in": 900}


        