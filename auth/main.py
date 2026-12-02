from fastapi import FastAPI, Query
from pydantic import BaseModel, Field
from uuid import UUID, uuid4
from auth.tokens import issue_token
from auth.config import Settings
import secrets, hashlib, base64
from urllib.parse import urlencode
from fastapi.responses import RedirectResponse
import httpx, jwt
from fastapi import HTTPException

settings = Settings()
app = FastAPI(title="Auth service")


class User(BaseModel):
    id : UUID
    name: str = Field(...,max_length=100)
    roles: list[str] = Field(default=["user"])

users: dict[str, User] = {}


def find_or_create(key: str, name: str) -> User:
    if key not in users:
        users[key] = User(id=uuid4(), name=name, roles=["user"])
    return users[key]
    
@app.get("/dev-login")
def dev_login(as_: str = Query(..., alias="as")):
    user = find_or_create(as_, as_)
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

GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GOOGLE_JWKS = "https://www.googleapis.com/oauth2/v3/certs"
google_keys = jwt.PyJWKClient(GOOGLE_JWKS)

@app.get("/callback")
def callback(code: str, state: str):
    verifier = pending.pop(state, None)
    if verifier is None:
        raise HTTPException(status_code=400, detail="state inconnu ou déjà utilisé")
    resp = httpx.post(GOOGLE_TOKEN, data= {
        "grant_type":"authorization_code",
        "code": code,
        "redirect_uri": settings.google_redirect_uri,
        "client_id": settings.google_client_id,
        "client_secret": settings.google_client_secret,
        "code_verifier": verifier,
    }, timeout=10)

    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail=resp.text)
    id_token = resp.json()["id_token"]

    try:
        key = google_keys.get_signing_key_from_jwt(id_token).key
        claims = jwt.decode(
            id_token, key,
            algorithms=["RS256"],
            audience=settings.google_client_id,
            issuer=["https://accounts.google.com", "accounts.google.com"],
        )
    except jwt.PyJWTError as e:
        raise HTTPException(status_code=502, detail=f"id_token invalide : {e}")
    user = find_or_create(claims["sub"], claims.get("name") or claims["email"])
    token = issue_token(user)
    return {"access_token": token, "token_type": "Bearer", "expires_in": 900}




    


        