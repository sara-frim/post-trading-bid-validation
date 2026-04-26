FROM python:3.13-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /code

RUN uv pip install --system keyring keyrings.google-artifactregistry-auth

COPY ./pyproject.toml /code/pyproject.toml
COPY ./uv.lock /code/uv.lock

RUN --mount=type=secret,id=gcp_artifact_access_token \
    GOOGLE_APPLICATION_CREDENTIALS=/run/secrets/gcp_artifact_access_token \
    uv sync --frozen --no-dev \
    --keyring-provider subprocess \
    --extra-index-url https://oauth2accesstoken@europe-north1-python.pkg.dev/prod-opti-platform-2e3r/pypi/simple/

### ------------------------------------------------- ###

FROM python:3.13-slim

WORKDIR /code
ENV PYTHONUNBUFFERED=1

COPY --from=builder /code /code
ENV PATH="$PATH:/code/.venv/bin"

COPY src/ ./src/
COPY app.py ./app.py

CMD [ "streamlit", "run", "app.py", "--server.port", "8080", "--server.address=0.0.0.0" ]
