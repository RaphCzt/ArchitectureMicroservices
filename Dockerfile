# Image commune aux deux services : mêmes dépendances (pyproject.toml + uv.lock),
# seul le code copié et la commande changent.
#   docker build --build-arg SERVICE=auth --build-arg PORT=8001 .
#   docker build --build-arg SERVICE=src  --build-arg PORT=8000 .
FROM python:3.14-slim

# uv, la même version majeure que celle qui a généré uv.lock
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1

WORKDIR /app

# 1. Les dépendances d'abord : cette couche reste en cache tant que
#    pyproject.toml et uv.lock ne changent pas, et elle est partagée par les deux services.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project --no-dev
ENV PATH="/app/.venv/bin:$PATH"

# 2. Puis le code du service, et seulement lui.
ARG SERVICE
ARG PORT
COPY ${SERVICE}/ ./${SERVICE}/
ENV SERVICE=${SERVICE} \
    PORT=${PORT}
EXPOSE ${PORT}

# Les clés ne sont PAS dans l'image : elles sont montées au lancement (voir compose.yaml).
# "fastapi run" écoute sur 0.0.0.0, donc accessible depuis l'extérieur du conteneur.
CMD ["sh", "-c", "exec fastapi run ${SERVICE}/main.py --port ${PORT}"]
