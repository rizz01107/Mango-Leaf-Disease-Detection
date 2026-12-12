import io
import os

import pytest
from PIL import Image

import app as app_module
from inference import InvalidImageError, MAX_PIXELS, preprocess_file


@pytest.fixture()
def client():
    app_module.app.config["TESTING"] = True
    app_module.app.config["WTF_CSRF_ENABLED"] = False
    return app_module.app.test_client()


def _register_and_login(c, email, password="password123", username="user"):
    c.post("/register", data=dict(username=username, email=email, phone="", password=password, confirm_password=password))
    return c.post("/login", data=dict(identifier=email, password=password))


def test_security_headers_present(client):
    r = client.get("/login")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "Referrer-Policy" in r.headers


def test_session_cookie_flags():
    assert app_module.app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app_module.app.config["SESSION_COOKIE_SAMESITE"] == "Lax"


def test_csrf_token_required_when_enabled(client):
    app_module.app.config["WTF_CSRF_ENABLED"] = True
    try:
        r = client.post("/login", data=dict(identifier="a@b.co", password="x"))
        assert r.status_code == 400
        page = client.get("/login").get_data(as_text=True)
        assert 'name="csrf_token"' in page and 'name="csrf-token"' in page     # form field and meta tag
    finally:
        app_module.app.config["WTF_CSRF_ENABLED"] = False


def test_short_password_rejected(client):
    client.post("/register", data=dict(username="shorty", email="short@example.com", phone="", password="abc", confirm_password="abc"))
    r = client.post("/login", data=dict(identifier="short@example.com", password="abc"))
    assert r.status_code == 200          # stays on the login page: the account was not created


def test_forgot_password_does_not_reveal_accounts(client):
    _register_and_login(client, "known@example.com", username="known")
    client.get("/logout")
    r1 = client.post("/forgot_password", data=dict(reset_method="email", identifier_email="known@example.com"))
    r2 = client.post("/forgot_password", data=dict(reset_method="email", identifier_email="nobody@example.com"))
    assert r1.status_code == r2.status_code == 302 and r1.headers["Location"] == r2.headers["Location"]
    assert "If an account" in client.get("/login").get_data(as_text=True)


def test_reset_token_works_once(client):
    _register_and_login(client, "reset@example.com", username="resetter")
    client.get("/logout")
    with app_module.app.app_context():
        user = app_module.User.query.filter_by(email="reset@example.com").first()
        token = app_module.generate_reset_token(user)
    assert client.get(f"/reset_password/{token}").status_code == 200
    r = client.post(f"/reset_password/{token}", data=dict(password="brandnewpass1", confirm_password="brandnewpass1"))
    assert r.status_code == 302
    assert client.get(f"/reset_password/{token}").status_code == 302          # link no longer valid
    assert client.post("/login", data=dict(identifier="reset@example.com", password="brandnewpass1")).status_code in (302, 303)


def test_tampered_reset_token_rejected(client):
    assert client.get("/reset_password/not-a-real-token").status_code == 302


def test_profile_photo_must_be_an_image(client):
    _register_and_login(client, "photo@example.com", username="photo")
    before = set(os.listdir(app_module.app.config["PROFILE_FOLDER"]))
    r = client.post("/profile", data={"username": "photo", "email": "photo@example.com", "phone": "",
                                      "profile_image": (io.BytesIO(b"<script>alert(1)</script>"), "evil.png")},
                    content_type="multipart/form-data")
    assert r.status_code == 200
    assert set(os.listdir(app_module.app.config["PROFILE_FOLDER"])) == before


@pytest.mark.parametrize("url", ["/admin", "/admin/api/stats"])
def test_admin_routes_forbidden_for_normal_user(client, url):
    _register_and_login(client, "normal@example.com", username="normal")
    assert client.get(url).status_code == 403


@pytest.mark.parametrize("url", ["/dashboard", "/history", "/profile", "/admin"])
def test_protected_routes_redirect_anonymous_users(client, url):
    r = client.get(url)
    assert r.status_code in (302, 303) and "/login" in r.headers["Location"]


def test_admin_can_open_admin_panel(client):
    r = client.post("/login", data=dict(identifier=app_module.ADMIN_EMAIL, password=os.environ["ADMIN_PASSWORD"]))
    assert r.status_code in (302, 303)
    assert client.get("/admin").status_code == 200


def test_login_rate_limit(client):
    app_module.limiter.reset()
    app_module.limiter.enabled = True
    try:
        codes = [client.post("/login", data=dict(identifier="x@y.zz", password="bad")).status_code for _ in range(12)]
        assert 429 in codes
    finally:
        app_module.limiter.enabled = False
        app_module.limiter.reset()


def test_internal_errors_are_not_shown_to_users(client, leaf_image, monkeypatch):
    _register_and_login(client, "err@example.com", username="err")
    if not app_module.classifier.available:
        pytest.skip("model not available")
    def boom(path): raise RuntimeError("secret-internal-detail")
    monkeypatch.setattr(app_module.classifier, "predict_file", boom)
    with open(leaf_image, "rb") as f:
        r = client.post("/predict_ajax", data={"file": (f, "leaf.jpg")}, content_type="multipart/form-data")
    assert r.status_code == 200 and r.get_json()["success"] is False
    assert "secret-internal-detail" not in r.get_data(as_text=True)


def test_chatbot_handles_invalid_json(client):
    _register_and_login(client, "chat@example.com", username="chat")
    r = client.post("/chatbot_query", data="not json", content_type="application/json")
    assert r.status_code == 200 and "reply" in r.get_json()


def test_huge_image_dimensions_are_refused(tmp_path):
    path = tmp_path / "huge.png"
    Image.new("L", (8000, 8000)).save(path)           # 64 megapixels, compresses to a tiny file
    assert 8000 * 8000 > MAX_PIXELS
    with pytest.raises(InvalidImageError):
        preprocess_file(str(path))


def test_advice_has_no_product_names_or_doses():
    for cls in app_module.CLASS_NAMES + ["Other"]:
        text = (app_module.get_nlp_advice(cls)["cure"] + app_module.get_nlp_advice(cls)["info"]).lower()
        assert "ppm" not in text and "streptocycline" not in text and "mg" not in text.split()


def test_every_post_form_template_carries_a_csrf_token():
    import glob, re
    pattern = re.compile(r"<form\b[^>]*?method=[\"']?post[\"']?[^>]*>(.{0,200})", re.I | re.S)
    checked = 0
    for path in glob.glob(os.path.join(app_module.app.root_path, "templates", "*.html")):
        text = open(path, encoding="utf-8").read()
        for m in pattern.finditer(text):
            checked += 1
            assert "csrf_token" in m.group(1), f"POST form without CSRF token in {os.path.basename(path)}"
    assert checked >= 10


@pytest.mark.parametrize("url", ["/dashboard", "/history", "/profile"])
def test_logged_in_pages_render(client, url):
    _register_and_login(client, "pages@example.com", username="pages")
    r = client.get(url)
    assert r.status_code == 200 and "csrf-token" in r.get_data(as_text=True)
