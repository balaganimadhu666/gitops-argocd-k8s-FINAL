# GitOps Dashboard image. Build it from the repository root:
#   docker build -t YOUR_DOCKERHUB_USERNAME/gitops-dashboard:1.0.0 .
#
# Two stages: the first installs the Python packages, the second copies only the
# result. Build tools stay behind, so the final image is smaller and has less to attack.

# ---- Stage 1: install the Python packages into a virtual environment ----------------
FROM python:3.13-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /build
# Copy the requirements file alone first. Docker caches this layer, so the packages
# are only downloaded again when requirements.txt changes, not on every code edit.
COPY src/backend/requirements.txt .
RUN pip install -r requirements.txt

# ---- Stage 2: the image that runs --------------------------------------------------
FROM python:3.13-slim AS runtime

# Values passed in by scripts/build-and-push.ps1 (or --build-arg). They end up in
# the image labels and in environment variables, so the dashboard can show them.
ARG APP_VERSION=0.0.0-dev
ARG BUILD_COMMIT=unknown
ARG BUILD_DATE=unknown

LABEL org.opencontainers.image.title="gitops-dashboard" \
      org.opencontainers.image.description="Demo web app that Argo CD deploys from Git to Kubernetes" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${BUILD_COMMIT}" \
      org.opencontainers.image.created="${BUILD_DATE}" \
      org.opencontainers.image.source="https://github.com/YOUR_GITHUB_USERNAME/gitops-argocd-k8s"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    APP_VERSION=${APP_VERSION} \
    BUILD_COMMIT=${BUILD_COMMIT} \
    BUILD_DATE=${BUILD_DATE} \
    PORT=8080 \
    CONFIG_DIR=/etc/gitops-config

# A normal user, so a bug in the app cannot act as root inside the container.
# The ID is a number because Kubernetes can only check "runAsNonRoot" against a number.
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin app

COPY --from=builder /opt/venv /opt/venv

WORKDIR /app/backend
COPY src/backend/app.py src/backend/config.py src/backend/gunicorn.conf.py ./
COPY src/frontend /app/frontend

USER 10001:10001

# Documentation only: it tells readers which port the app listens on.
# Publishing the port is done with "docker run -p" or a Kubernetes Service.
EXPOSE 8080

# Used by "docker ps" to show healthy or unhealthy. Kubernetes ignores this line
# and uses the probes in k8s/deployment.yaml instead.
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/healthz' % os.environ.get('PORT', '8080'), timeout=2)"]

CMD ["gunicorn", "--config", "gunicorn.conf.py", "app:create_app()"]
