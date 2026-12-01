import time
import jwt 

with open("keys/private.pem") as f:
    private_key = f.read()

def issue_token(user):
    claims = {
        "iss":"http://localhost:8001",
        "sub":str(user.id),
        "aud":"tasks-api",
        "iat":int(time.time()),
        "exp":int(time.time()+900),
        "roles":user.roles
    }
    return jwt.encode(claims, private_key, algorithm="RS256")







