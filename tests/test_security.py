"""Tests de sécurité et de robustesse de l'API (validation d'entrées, erreurs HTTP, liens symboliques)."""

import pytest


@pytest.mark.parametrize("payload", [[1], "texte", 42, [{"url": "https://github.com/a/b"}]])
def test_git_payload_must_be_json_object(client, payload):
    r = client.post("/predict_git", json=payload)
    assert r.status_code == 400
    assert "error" in r.get_json()


@pytest.mark.parametrize(
    "url",
    [
        "https://[invalide",
        "https://github.com/compte",
        "https://github.com/compte/",
        "https://github.com:8443/proprietaire/depot",
        "https://github.com:abc/proprietaire/depot",
        "https://utilisateur:motdepasse@github.com/proprietaire/depot",
        "https://github.com/proprietaire/depot?ref=main",
        "https://github.com/proprietaire/depot#readme",
    ],
)
def test_git_url_is_rejected_before_cloning(client, monkeypatch, url):
    """L'URL doit être refusée par la validation : aucun `git clone` ne doit être lancé."""

    def must_not_run(*args, **kwargs):
        raise AssertionError("subprocess.run ne doit pas être appelé pour une URL invalide")

    monkeypatch.setattr(client.application.view_functions["predict_git"].__globals__["subprocess"], "run", must_not_run)
    r = client.post("/predict_git", json={"url": url})
    assert r.status_code == 400
    assert "error" in r.get_json()


def test_git_symlinked_python_file_is_ignored(client, monkeypatch):
    """Un fichier .py qui est un lien symbolique (ex. vers un fichier du serveur) n'est jamais analysé."""
    import os

    appmod = client.application.view_functions["predict_git"].__globals__
    secret = os.path.join(appmod["PROJECT_DIR"], "app", "app.py")  # fichier réel du serveur

    def fake_clone(cmd, **kwargs):
        target = cmd[-1]
        os.makedirs(target)
        try:
            os.symlink(secret, os.path.join(target, "lien.py"))
        except (OSError, NotImplementedError):
            pytest.skip("Liens symboliques indisponibles sur ce système")

    monkeypatch.setattr(appmod["subprocess"], "run", fake_clone)
    r = client.post("/predict_git", json={"url": "https://github.com/proprietaire/depot"})
    assert r.status_code == 400
    assert "Aucun fichier Python" in r.get_json()["error"]


@pytest.mark.parametrize(
    "method,path",
    [("get", "/predict"), ("get", "/predict_one"), ("get", "/predict_git"), ("post", "/health"), ("delete", "/")],
)
def test_wrong_method_returns_json_405(client, method, path):
    r = getattr(client, method)(path)
    assert r.status_code == 405
    assert r.is_json and "error" in r.get_json()
    assert r.headers.get("Allow")


def test_405_allow_header_lists_real_methods(client):
    r = client.get("/predict")
    assert "POST" in r.headers["Allow"]


@pytest.mark.parametrize("path", ["/predict_one", "/predict_code", "/predict_git"])
def test_json_endpoints_reject_non_object_body(client, path):
    r = client.post(path, json=[1, 2, 3])
    assert r.status_code == 400
    assert "error" in r.get_json()