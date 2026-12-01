"""Tests for the GitOps Dashboard backend. Run them with:  pytest  (inside src/backend)."""

from config import DEFAULT_PORT, load_live_config, load_settings


# ---- Health checks ------------------------------------------------------------------


def test_healthz_reports_ok_and_pod_name(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "pod": "pod-a"}
    assert response.headers["Cache-Control"] == "no-store"


def test_readyz_is_ready_when_page_and_configmap_exist(client):
    response = client.get("/readyz")
    body = response.get_json()
    assert response.status_code == 200
    assert body["status"] == "ready"
    assert body["checks"] == {"frontend": "ok", "config": "configmap"}


def test_readyz_is_not_ready_when_the_page_is_missing(make_client, tmp_path):
    response = make_client(FRONTEND_DIR=str(tmp_path / "nowhere")).get("/readyz")
    assert response.status_code == 503
    assert response.get_json()["status"] == "not ready"
    assert response.get_json()["checks"]["frontend"] == "missing"


def test_readyz_still_ready_with_defaults_when_there_is_no_configmap(make_client, tmp_path):
    response = make_client(CONFIG_DIR=str(tmp_path / "nowhere")).get("/readyz")
    assert response.status_code == 200
    assert response.get_json()["checks"]["config"] == "defaults"


# ---- JSON API -----------------------------------------------------------------------


def test_api_info_has_release_pod_runtime_and_config(client):
    body = client.get("/api/info").get_json()
    assert body["app"] == "gitops-dashboard"
    assert body["version"] == "1.2.3"
    assert body["build"] == {"commit": "abc1234", "date": "2026-11-15"}
    assert body["pod"] == {"name": "pod-a", "ip": "10.0.0.5", "node": "node-1", "namespace": "gitops-demo"}
    assert body["runtime"]["uptime_seconds"] >= 0
    assert body["config"]["theme"] == "emerald"
    assert len(body["config"]["revision"]) == 8
    assert body["server_time"].endswith("Z")


def test_requests_served_ignores_probes_and_metrics(client):
    for path in ("/healthz", "/readyz", "/metrics"):
        client.get(path)
    assert client.get("/api/info").get_json()["requests_served"] == 0
    assert client.get("/api/info").get_json()["requests_served"] == 1


def test_api_config_reads_the_configmap_files(client):
    body = client.get("/api/config").get_json()
    assert body["environment"] == "minikube-dev"
    assert body["banner_message"] == "Hello from Git"
    assert body["theme"] == "emerald"
    assert body["source"] == "configmap"


def test_config_changes_are_picked_up_without_a_restart(client, config_dir):
    before = client.get("/api/config").get_json()
    (config_dir / "theme").write_text("rose\n", encoding="utf-8")
    after = client.get("/api/config").get_json()
    assert after["theme"] == "rose"
    assert after["revision"] != before["revision"]


def test_unknown_theme_falls_back_to_the_default(client, config_dir):
    (config_dir / "theme").write_text("hot-pink", encoding="utf-8")
    assert client.get("/api/config").get_json()["theme"] == "indigo"


def test_banner_is_one_clean_line_with_a_length_limit(config_dir):
    (config_dir / "banner_message").write_text("line one\n\n   line   two\x07" + "x" * 500, encoding="utf-8")
    banner = load_live_config(config_dir).banner_message
    assert banner.startswith("line one line two")
    assert "\n" not in banner and "\x07" not in banner
    assert len(banner) <= 200


def test_defaults_are_used_when_the_config_folder_is_missing(tmp_path):
    config = load_live_config(tmp_path / "nowhere")
    assert config.source == "defaults"
    assert config.theme == "indigo"
    assert config.environment == "local"


# ---- Web page, static files and security --------------------------------------------


def test_index_page_is_served_with_security_headers(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"<title>test</title>" in response.data
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Cache-Control"] == "no-cache"


def test_static_files_are_served_with_the_right_type(client):
    css = client.get("/css/style.css")
    js = client.get("/js/app.js")
    icon = client.get("/favicon.svg")
    assert css.status_code == 200 and css.mimetype == "text/css"
    assert js.status_code == 200 and js.mimetype in ("text/javascript", "application/javascript")
    assert icon.status_code == 200 and icon.mimetype == "image/svg+xml"


def test_files_outside_the_static_folders_cannot_be_read(client):
    assert client.get("/css/%2e%2e/index.html").status_code == 404
    assert client.get("/css/..%2f..%2fapp.py").status_code == 404
    assert client.get("/index.html").status_code == 404


def test_unknown_paths_return_json_404(client):
    response = client.get("/nope")
    assert response.status_code == 404
    assert response.get_json() == {"error": "Not Found", "status": 404}


def test_wrong_method_returns_json_405(client):
    response = client.post("/api/info")
    assert response.status_code == 405
    assert response.get_json()["status"] == 405


# ---- Metrics ------------------------------------------------------------------------


def test_metrics_use_the_prometheus_text_format(client):
    client.get("/api/config")
    response = client.get("/metrics")
    text = response.get_data(as_text=True)
    assert response.status_code == 200
    assert response.headers["Content-Type"].startswith("text/plain")
    assert 'gitops_dashboard_info{version="1.2.3",commit="abc1234",pod="pod-a"} 1' in text
    assert "# TYPE gitops_dashboard_http_requests_total counter" in text
    assert 'gitops_dashboard_http_requests_total{endpoint="/api/config",status="200"} 1' in text


def test_metrics_escape_label_values(make_client):
    text = make_client(APP_VERSION='1.0"x').get("/metrics").get_data(as_text=True)
    assert 'version="1.0\\"x"' in text


# ---- Startup settings ---------------------------------------------------------------


def test_settings_have_safe_defaults():
    settings = load_settings({})
    assert settings.app_version == "0.0.0-dev"
    assert settings.port == DEFAULT_PORT
    assert settings.namespace == "not-in-kubernetes"
    assert settings.frontend_dir.name == "frontend"


def test_invalid_port_falls_back_to_the_default():
    assert load_settings({"PORT": "abc"}).port == DEFAULT_PORT
    assert load_settings({"PORT": "70000"}).port == DEFAULT_PORT
    assert load_settings({"PORT": "9090"}).port == 9090
