import time
import jwt 

with open("/home/cytech/Archi Microservices/src/keys/private.pem") as f:
    private_key = f.read()

claims = {
    "iss":"http://localhost:8001",
    "sub":"raph",
    "aud":"tasks-api",
    "iat":int(time.time()),
    "exp":int(time.time()+900)
}

token = jwt.encode(claims, private_key, algorithm="RS256")
print(token)

