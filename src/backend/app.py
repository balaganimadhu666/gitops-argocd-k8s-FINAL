"""GitOps Dashboard backend (Flask).

Serves the web page from ../frontend and a small JSON API. Every response that
describes the app also names the pod that produced it. That is what lets the
page show load balancing and rolling updates while Argo CD deploys changes.

Run locally for development:   python app.py
Run in the container:          gunicorn --config gunicorn.conf.py "app:create_app()"
"""

from __future__ import annotations

import os
import platform
import threading
import time
from collections import Counter
from datetime import datetime, timezone

from flask import Flask, Response, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from config import APP_NAME, Settings, load_live_config, load_settings

# Kubernetes and monitoring tools call these paths, people do not. They are left
# out of "requests served" so the number reflects real use.
PROBE_PATHS = frozenset({"/healthz", "/readyz", "/metrics"})

# The page loads no files from other websites, and nothing can embed it in a frame.
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


class RequestStats:
    """Thread-safe request counters. Gunicorn runs several threads in one process."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._served = 0
        self._by_endpoint: Counter[tuple[str, int]] = Counter()

    def record(self, endpoint: str, status: int, counted: bool) -> None:
        with self._lock:
            if counted:
                self._served += 1
            self._by_endpoint[(endpoint, status)] += 1

    @property
    def served(self) -> int:
        with self._lock:
            return self._served

    def by_endpoint(self) -> dict[tuple[str, int], int]:
        with self._lock:
            return dict(self._by_endpoint)


def _iso(moment: datetime) -> str:
    """UTC time like 2026-11-15T10:30:00Z."""
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _label(value: str) -> str:
    """Escape a value for use inside a Prometheus label."""
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _metrics_text(settings: Settings, stats: RequestStats, uptime: float) -> str:
    """Metrics in the Prometheus text format, written by hand to avoid a dependency."""
    lines = [
        "# HELP gitops_dashboard_info Build and pod information. The value is always 1.",
        "# TYPE gitops_dashboard_info gauge",
        (
            f'gitops_dashboard_info{{version="{_label(settings.app_version)}",'
            f'commit="{_label(settings.build_commit)}",pod="{_label(settings.pod_name)}"}} 1'
        ),
        "# HELP gitops_dashboard_uptime_seconds Seconds since this process started.",
        "# TYPE gitops_dashboard_uptime_seconds gauge",
        f"gitops_dashboard_uptime_seconds {uptime:.1f}",
        "# HELP gitops_dashboard_http_requests_total Responses sent, by endpoint and status code.",
        "# TYPE gitops_dashboard_http_requests_total counter",
    ]
    for (endpoint, status), count in sorted(stats.by_endpoint().items()):
        lines.append(
            f'gitops_dashboard_http_requests_total{{endpoint="{_label(endpoint)}",status="{status}"}} {count}'
        )
    return "\n".join(lines) + "\n"


def create_app(settings: Settings | None = None) -> Flask:
    """Build the Flask application. Tests pass their own settings."""
    settings = settings or load_settings()
    app = Flask(__name__, static_folder=None)  # static files are served by the routes below

    stats = RequestStats()
    started_at = datetime.now(timezone.utc)
    started_clock = time.monotonic()

    # ---- Web page and static files -------------------------------------------------

    @app.get("/")
    def index() -> Response:
        return send_from_directory(settings.frontend_dir, "index.html")

    @app.get("/favicon.svg")
    def favicon() -> Response:
        return send_from_directory(settings.frontend_dir, "favicon.svg")

    @app.get("/<any(css,js,fonts):folder>/<path:filename>")
    def assets(folder: str, filename: str) -> Response:
        # send_from_directory refuses paths that try to leave the folder (../).
        return send_from_directory(settings.frontend_dir / folder, filename)

    # ---- Health checks used by Kubernetes ------------------------------------------

    @app.get("/healthz")
    def healthz() -> Response:
        """Liveness: the process is running and can answer. Nothing else is checked."""
        return jsonify(status="ok", pod=settings.pod_name)

    @app.get("/readyz")
    def readyz():
        """Readiness: this pod can serve the page, so Kubernetes may send traffic to it."""
        index_file = settings.frontend_dir / "index.html"
        frontend_ok = index_file.is_file() and os.access(index_file, os.R_OK)
        config = load_live_config(settings.config_dir)
        body = {
            "status": "ready" if frontend_ok else "not ready",
            "pod": settings.pod_name,
            "checks": {"frontend": "ok" if frontend_ok else "missing", "config": config.source},
        }
        return jsonify(body), (200 if frontend_ok else 503)

    # ---- JSON API used by the page -------------------------------------------------

    @app.get("/api/info")
    def api_info() -> Response:
        """One snapshot of this pod: release, pod identity, live config and counters."""
        return jsonify(
            {
                "app": APP_NAME,
                "version": settings.app_version,
                "build": {"commit": settings.build_commit, "date": settings.build_date},
                "pod": {
                    "name": settings.pod_name,
                    "ip": settings.pod_ip,
                    "node": settings.node_name,
                    "namespace": settings.namespace,
                },
                "runtime": {
                    "python": platform.python_version(),
                    "uptime_seconds": round(time.monotonic() - started_clock, 1),
                    "started_at": _iso(started_at),
                },
                "requests_served": stats.served,
                "config": load_live_config(settings.config_dir).as_dict(),
                "server_time": _iso(datetime.now(timezone.utc)),
            }
        )

    @app.get("/api/config")
    def api_config() -> Response:
        """Only the ConfigMap-managed values."""
        return jsonify(load_live_config(settings.config_dir).as_dict())

    @app.get("/metrics")
    def metrics() -> Response:
        text = _metrics_text(settings, stats, time.monotonic() - started_clock)
        return Response(text, mimetype="text/plain", headers={"Content-Type": "text/plain; version=0.0.4; charset=utf-8"})

    # ---- Errors and headers --------------------------------------------------------

    @app.errorhandler(Exception)
    def handle_error(error: Exception):
        if isinstance(error, HTTPException):
            response = jsonify(error=error.name, status=error.code)
            response.status_code = error.code or 500
            return response
        app.logger.exception("Unhandled error")
        return jsonify(error="Internal Server Error", status=500), 500

    @app.after_request
    def finish(response: Response) -> Response:
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)

        if request.path.startswith("/api/") or request.path in PROBE_PATHS:
            response.headers["Cache-Control"] = "no-store"
        elif response.status_code in (200, 304):
            # Static files: the browser may keep them but must check for a newer
            # version each time, so a new release is never hidden by the cache.
            response.headers["Cache-Control"] = "no-cache"

        endpoint = request.url_rule.rule if request.url_rule else "unmatched"
        stats.record(endpoint, response.status_code, counted=request.path not in PROBE_PATHS)
        return response

    return app


if __name__ == "__main__":
    # Development server only. The container uses gunicorn (see gunicorn.conf.py).
    _settings = load_settings()
    create_app(_settings).run(host="127.0.0.1", port=_settings.port)
