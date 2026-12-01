# El enlace de instalación en Cloud Run: la página, la guía y el instalador con
# los programas que usa (gcloud, Node 22 con wrangler, Python 3.12).
#
# No se construye desde la raíz del repositorio. desplegar.ps1 arma una carpeta
# con este archivo y, en app/, solo lo que el instalador necesita (lo que git
# tiene en el commit, sin .env ni datos de semestres). Ver docs/instalador.md,
# «El enlace de instalación».

FROM node:22-bookworm-slim AS node

FROM python:3.12-slim-bookworm

# Node y npm, tal cual vienen en la imagen oficial.
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx

# gcloud, del repositorio de paquetes de Google.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl gnupg tzdata \
    && curl -fsSL https://packages.cloud.google.com/apt/doc/apt-key.gpg \
       | gpg --dearmor -o /usr/share/keyrings/cloud.google.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" \
       > /etc/apt/sources.list.d/google-cloud-sdk.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends google-cloud-cli \
    && apt-get purge -y curl gnupg && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY app/ /app/

# Las dependencias del sitio quedan en la imagen: así el instalador no corre
# npm ci en cada instalación (principal.dependencias_web lo salta).
RUN cd web && npm ci --no-audit --no-fund

# Sin root. El instalador escribe solo en web/ (wrangler.<curso>.toml,
# public/py) y en carpetas temporales.
RUN useradd --create-home --uid 10001 enlace && chown -R enlace /app/web
USER enlace

ENV PYTHONUNBUFFERED=1 PYTHONUTF8=1 PYTHONIOENCODING=utf-8 TZ=America/Santiago \
    CLOUDSDK_CORE_DISABLE_PROMPTS=1 CLOUDSDK_CORE_DISABLE_USAGE_REPORTING=1 \
    WRANGLER_SEND_METRICS=false
# Cloud Run define PORT, y el servicio escucha en él. ENLACE_CLIENT_ID y
# ENLACE_DOMINIOS los pone desplegar.ps1.
CMD ["python", "-m", "instalador.enlace.servicio"]
