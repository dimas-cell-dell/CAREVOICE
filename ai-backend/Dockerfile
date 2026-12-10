FROM ghcr.io/astral-sh/uv:0.12.0 AS uv
FROM python:3.11-slim AS build
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /service
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

FROM python:3.11-slim AS cpu
WORKDIR /service
ENV PYTHONDONTWRITEBYTECODE=1
COPY --from=build /service/.venv /service/.venv
COPY app ./app
USER 65532:65532
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s CMD ["/service/.venv/bin/python", "-m", "app.healthcheck"]
ENTRYPOINT ["/service/.venv/bin/uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--ws-max-size", "65536"]

FROM nvidia/cuda:12.3.2-cudnn9-runtime-ubuntu22.04 AS gpu-build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PYTHON_INSTALL_DIR=/opt/python UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /service
COPY pyproject.toml uv.lock ./
RUN uv python install 3.11.15 \
    && uv sync --locked --python 3.11.15 --extra stt --no-dev --no-install-project

FROM nvidia/cuda:12.3.2-cudnn9-runtime-ubuntu22.04 AS gpu
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates ffmpeg \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /service
ENV PYTHONDONTWRITEBYTECODE=1
COPY --from=gpu-build /opt/python /opt/python
COPY --from=gpu-build /opt/venv /opt/venv
COPY app ./app
USER 65532:65532
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s CMD ["/opt/venv/bin/python", "-m", "app.healthcheck"]
ENTRYPOINT ["/opt/venv/bin/uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--ws-max-size", "65536"]
