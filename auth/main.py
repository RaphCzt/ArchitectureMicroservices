from fastapi import FastAPI, Query
from pydantic import BaseModel, Field
from uuid import UUID, uuid4
from auth.tokens import issue_token
from auth.config import Settings
import secrets, hashlib, base64
from urllib.parse import urlencode
from fastapi.responses import RedirectResponse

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

GOOGLE_AUTHORIZE = "https://accounts.google.com/o/oauth2/v2/auth"
pending: dict[str,str] = {}

@app.get("/login")
def login():
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    verifier_bytes = verifier.encode()
    digest = hashlib.sha256(verifier_bytes).digest()
    b64 = base64.urlsafe_b64encode(digest)
    challenge = b64.rstrip(b"=").decode()
    pending[state] = verifier

    params = {
        "response_type": "code",
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "scope": "openid email profile",                     
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    return RedirectResponse(f"{GOOGLE_AUTHORIZE}?{urlencode(params)}")
    


        