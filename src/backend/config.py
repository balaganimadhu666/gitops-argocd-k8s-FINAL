"""Settings and live configuration for the GitOps Dashboard backend.

There are two kinds of configuration, and the difference matters for GitOps:

* Startup settings come from environment variables. The Dockerfile sets the
  build information, and Kubernetes (the "Downward API") sets the pod details.
  They do not change while the process runs.

* Live settings are small files that Kubernetes mounts from a ConfigMap
  (k8s/configmap.yaml). They are read again on every request. When Argo CD
  applies a new ConfigMap from Git, kubelet updates the mounted files and the
  page changes without restarting the pod.
"""

from __future__ import annotations

import hashlib
import os
import socket
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Mapping

APP_NAME = "gitops-dashboard"

DEFAULT_PORT = 8080
DEFAULT_CONFIG_DIR = "/etc/gitops-config"

ALLOWED_THEMES = ("indigo", "emerald", "amber", "rose", "slate")
DEFAULT_THEME = "indigo"
DEFAULT_ENVIRONMENT = "local"
DEFAULT_BANNER = "No ConfigMap found. Deploy to Kubernetes to see text managed in Git."
MAX_ENVIRONMENT_LENGTH = 40
MAX_BANNER_LENGTH = 200


@dataclass(frozen=True)
class Settings:
    """Values that stay the same for the life of the process."""

    app_version: str
    build_commit: str
    build_date: str
    pod_name: str
    pod_ip: str
    node_name: str
    namespace: str
    port: int
    config_dir: Path
    frontend_dir: Path


def _parse_port(raw: str | None, default: int) -> int:
    """Return a valid TCP port, or the default if the value is missing or wrong."""
    try:
        port = int(raw) if raw else default
    except ValueError:
        return default
    return port if 1 <= port <= 65535 else default


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Read startup settings from environment variables.

    `env` exists so tests can pass a plain dictionary instead of touching the
    real environment.
    """
    env = os.environ if env is None else env
    backend_dir = Path(__file__).resolve().parent
    default_frontend = backend_dir.parent / "frontend"  # src/backend -> src/frontend
    return Settings(
        app_version=env.get("APP_VERSION", "0.0.0-dev"),
        build_commit=env.get("BUILD_COMMIT", "unknown"),
        build_date=env.get("BUILD_DATE", "unknown"),
        pod_name=env.get("POD_NAME") or socket.gethostname(),
        pod_ip=env.get("POD_IP", "unknown"),
        node_name=env.get("NODE_NAME", "unknown"),
        namespace=env.get("POD_NAMESPACE", "not-in-kubernetes"),
        port=_parse_port(env.get("PORT"), DEFAULT_PORT),
        config_dir=Path(env.get("CONFIG_DIR", DEFAULT_CONFIG_DIR)),
        frontend_dir=Path(env.get("FRONTEND_DIR") or default_frontend),
    )


@dataclass(frozen=True)
class LiveConfig:
    """Settings that come from the ConfigMap and can change while running."""

    environment: str
    banner_message: str
    theme: str
    revision: str  # short fingerprint of the three values above
    source: str  # "configmap" if at least one file was found, otherwise "defaults"

    def as_dict(self) -> dict[str, str]:
        return asdict(self)


def _read_text(path: Path) -> str | None:
    """Return the file's text, or None if it is missing or unreadable."""
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _clean_line(value: str, limit: int) -> str:
    """Return one line of printable text no longer than `limit` characters.

    The value comes from a file that people edit, so it is cleaned before use.
    """
    collapsed = " ".join(value.split())
    printable = "".join(ch for ch in collapsed if ch.isprintable())
    return printable[:limit].rstrip()


def load_live_config(config_dir: Path) -> LiveConfig:
    """Read the ConfigMap files. Missing or invalid values fall back to defaults."""
    raw_environment = _read_text(config_dir / "environment")
    raw_banner = _read_text(config_dir / "banner_message")
    raw_theme = _read_text(config_dir / "theme")

    found = any(raw is not None for raw in (raw_environment, raw_banner, raw_theme))

    environment = _clean_line(raw_environment or "", MAX_ENVIRONMENT_LENGTH) or DEFAULT_ENVIRONMENT
    banner = _clean_line(raw_banner or "", MAX_BANNER_LENGTH) or DEFAULT_BANNER
    theme = _clean_line(raw_theme or "", 20).lower()
    if theme not in ALLOWED_THEMES:
        theme = DEFAULT_THEME

    fingerprint = f"{environment}\n{banner}\n{theme}".encode("utf-8")
    revision = hashlib.sha256(fingerprint).hexdigest()[:8]

    return LiveConfig(
        environment=environment,
        banner_message=banner,
        theme=theme,
        revision=revision,
        source="configmap" if found else "defaults",
    )
