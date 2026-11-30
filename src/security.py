from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt

bearer = HTTPBearer(auto_error=False)
with open("/home/cytech/Archi Microservices/src/keys/public.pem") as f:
    PUBLIC_KEY = f.read()

def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if creds is None:
        raise HTTPException(status_code=401, detail="jeton manquant", headers={"WWW-Authenticate":"Bearer"})
    try:
        claims = jwt.decode(
            creds.credentials,
            PUBLIC_KEY,
            algorithms=["RS256"],
            audience="tasks-api",
            issuer="http://localhost:8001"
        )
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="jeton invalide", headers={"WWW-Authenticate":"Bearer"})
    return claims
