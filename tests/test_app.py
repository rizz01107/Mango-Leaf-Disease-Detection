import io

import pytest

import app as app_module


@pytest.fixture(scope="module")
def client():
    app_module.app.config["TESTING"] = True
    app_module.app.config["WTF_CSRF_ENABLED"] = False      # CSRF is tested in test_security.py
    return app_module.app.test_client()


@pytest.fixture(scope="module")
def logged_in(client):
    client.post("/register", data=dict(username="tester", email="t@example.com", phone="",
                                       password="password123", confirm_password="password123"))
    r = client.post("/login", data=dict(identifier="t@example.com", password="password123"))
    assert r.status_code in (302, 303)
    return client


def _upload(client, data, name):
    return client.post("/predict_ajax", data={"file": (io.BytesIO(data), name)},
                       content_type="multipart/form-data")


@pytest.mark.parametrize("url", ["/", "/about", "/help", "/terms", "/login", "/register"])
def test_public_pages_load(client, url):
    assert client.get(url).status_code == 200


def test_dashboard_requires_login(client):
    r = client.get("/dashboard")
    assert r.status_code in (302, 303) and "/login" in r.headers["Location"]


def test_valid_image_prediction(logged_in, leaf_image):
    if not app_module.classifier.available:
        pytest.skip("model not available")
    with open(leaf_image, "rb") as f:
        r = _upload(logged_in, f.read(), "leaf.jpg")
    body = r.get_json()
    assert r.status_code == 200 and body["success"] is True
    assert body["prediction"] in app_module.CLASS_NAMES + ["Other"]
    assert body["confidence"].endswith("%")
    assert body["image_url"] and body["cure"] and body["info"]
    assert "not a replacement" in body["disclaimer"].lower() or "research prototype" in body["disclaimer"].lower()


def test_wrong_extension_rejected(logged_in):
    body = _upload(logged_in, b"hello", "notes.txt").get_json()
    assert body["success"] is False


def test_corrupt_image_rejected_and_not_kept(logged_in):
    import os
    before = set(os.listdir(app_module.app.config["UPLOAD_FOLDER"]))
    body = _upload(logged_in, b"not an image", "x.jpg").get_json()
    assert body["success"] is False
    assert set(os.listdir(app_module.app.config["UPLOAD_FOLDER"])) == before


def test_missing_file_rejected(logged_in):
    r = logged_in.post("/predict_ajax", data={}, content_type="multipart/form-data")
    assert r.get_json()["success"] is False


def test_oversized_upload_rejected(logged_in):
    r = _upload(logged_in, b"0" * (9 * 1024 * 1024), "big.jpg")
    assert r.status_code == 413


def test_model_unavailable_gives_clean_error(logged_in, leaf_image, monkeypatch):
    monkeypatch.setattr(app_module.classifier, "model", None)
    with open(leaf_image, "rb") as f:
        body = _upload(logged_in, f.read(), "leaf.jpg").get_json()
    assert body["success"] is False and "not available" in body["error"]
