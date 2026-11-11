# Forja en un contenedor Linux (plan de la fase 7, §6; ADR-0052): la API con la web compilada, o
# un worker remoto (`forja worker`). MT5 y la paridad no van aquí: siguen en el PC (ADR-0009).

# 1. La web compilada.
FROM node:24-slim AS web
WORKDIR /forja/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# 2. Python 3.14 con uv (ADR-0002) y el núcleo.
FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim
WORKDIR /forja
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    FORJA_DATA_STORE=/datos \
    FORJA_SIN_NOTIFICACIONES=1
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY core ./core
COPY api ./api
COPY cli ./cli
COPY workers ./workers
COPY copiloto ./copiloto
COPY mql ./mql
RUN uv sync --frozen --no-dev
COPY --from=web /forja/web/dist ./web/dist
VOLUME ["/datos"]
EXPOSE 8765
# Dentro del contenedor escucha en todas sus interfaces; docker-compose.yml solo lo publica en el
# 127.0.0.1 de la máquina (la API no tiene usuarios: por fuera, con un túnel SSH).
CMD ["uv", "run", "--no-sync", "forja", "web", "--host", "0.0.0.0", "--puerto", "8765"]
