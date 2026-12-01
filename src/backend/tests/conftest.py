"""Shared test fixtures. Each test gets its own temporary frontend and ConfigMap folders."""

import pytest

from app import create_app
from config import load_settings


@pytest.fixture()
def frontend_dir(tmp_path):
    root = tmp_path / "frontend"
    for folder in ("css", "js", "fonts"):
        (root / folder).mkdir(parents=True)
    (root / "index.html").write_text("<!doctype html><title>test</title>", encoding="utf-8")
    (root / "favicon.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
    (root / "css" / "style.css").write_text("body { margin: 0 }", encoding="utf-8")
    (root / "js" / "app.js").write_text("console.log('hi')", encoding="utf-8")
    return root


@pytest.fixture()
def config_dir(tmp_path):
    """A folder that looks like a mounted ConfigMap: one file per key."""
    root = tmp_path / "config"
    root.mkdir()
    (root / "environment").write_text("minikube-dev\n", encoding="utf-8")
    (root / "banner_message").write_text("Hello from Git\n", encoding="utf-8")
    (root / "theme").write_text("emerald\n", encoding="utf-8")
    return root


@pytest.fixture()
def make_client(frontend_dir, config_dir):
    """Build a test client. Pass environment overrides as keyword arguments."""

    def _make(**overrides):
        env = {
            "APP_VERSION": "1.2.3",
            "BUILD_COMMIT": "abc1234",
            "BUILD_DATE": "2026-11-15",
            "POD_NAME": "pod-a",
            "POD_IP": "10.0.0.5",
            "NODE_NAME": "node-1",
            "POD_NAMESPACE": "gitops-demo",
            "CONFIG_DIR": str(config_dir),
            "FRONTEND_DIR": str(frontend_dir),
        }
        env.update(overrides)
        return create_app(load_settings(env)).test_client()

    return _make


@pytest.fixture()
def client(make_client):
    return make_client()
