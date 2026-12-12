"""Regression tests for problems found in the end-to-end quality audit (see docs/FINAL_AUDIT_REPORT.md)."""
import glob
import io
import os
import re
import threading
import time
from datetime import datetime, timedelta

import numpy as np
import pytest
from PIL import Image

import app as app_module
from inference import DEFAULT_CONFIDENCE_THRESHOLD, LeafClassifier, _parse_threshold, preprocess_file

TEMPLATES = os.path.join(app_module.app.root_path, "templates")


@pytest.fixture()
def client():
    app_module.app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    return app_module.app.test_client()


def _jpeg(seed=0):
    rng = np.random.default_rng(seed)
    buf = io.BytesIO()
    Image.fromarray(rng.integers(0, 255, (240, 320, 3), dtype=np.uint8)).save(buf, format="JPEG")
    return buf.getvalue()


def _user(email, username="user"):
    c = app_module.app.test_client()
    c.post("/register", data=dict(username=username, email=email, phone="", password="password123", confirm_password="password123"))
    c.post("/login", data=dict(identifier=email, password="password123"))
    return c


def _admin():
    c = app_module.app.test_client()
    c.post("/login", data=dict(identifier=app_module.ADMIN_EMAIL, password=os.environ["ADMIN_PASSWORD"]))
    return c


def _upload(c, name="leaf.jpg", data=None):
    return c.post("/predict_ajax", data={"file": (io.BytesIO(data or _jpeg()), name)}, content_type="multipart/form-data")


def _stored():
    return set(os.listdir(app_module.app.config["UPLOAD_FOLDER"]))


def _record_ids(c):
    return re.findall(r"delete_history/(\d+)", c.get("/history").get_data(as_text=True))


# ---- help page: its jQuery and ticket script were never rendered (base.html had no extra_js block)
def test_help_page_includes_its_ticket_script(client):
    html = client.get("/help").get_data(as_text=True)
    assert "jquery-3.6.0.min.js" in html
    assert "/submit_ticket" in html and "successMessage" in html
    assert html.index("jquery-3.6.0.min.js") > html.index("bootstrap.bundle.min.js")


# ---- uploads
def test_very_long_file_names_do_not_crash_the_upload(client):
    c = _user("long@example.com", "longname")
    before = _stored()
    r = _upload(c, name="a" * 300 + ".jpg")
    new = _stored() - before
    assert r.status_code == 200 and r.get_json()["success"] is True
    assert len(new) == 1 and len(next(iter(new))) < 120


def test_deleting_a_history_record_removes_the_stored_photo():
    c = _user("del1@example.com", "del1")
    before = _stored(); _upload(c)
    new = _stored() - before; assert len(new) == 1
    c.post(f"/delete_history/{_record_ids(c)[0]}")
    assert not (_stored() & new)


def test_clearing_history_removes_all_stored_photos():
    c = _user("del2@example.com", "del2")
    before = _stored(); _upload(c, data=_jpeg(1)); _upload(c, data=_jpeg(2))
    new = _stored() - before; assert len(new) == 2
    c.post("/clear_all_history")
    assert not (_stored() & new) and _record_ids(c) == []


def test_admin_deletions_remove_stored_photos():
    u = _user("del3@example.com", "del3"); admin = _admin()
    before = _stored(); _upload(u, data=_jpeg(3))
    first = _stored() - before; assert len(first) == 1
    with app_module.app.app_context():
        pred = app_module.Prediction.query.order_by(app_module.Prediction.id.desc()).first(); pid = pred.id; uid = pred.user_id
    assert admin.post(f"/admin/delete_prediction/{pid}").status_code in (302, 303)
    assert not (_stored() & first)
    before = _stored(); _upload(u, data=_jpeg(4))
    second = _stored() - before; assert len(second) == 1
    assert admin.post(f"/admin/delete_user/{uid}").status_code in (302, 303)
    assert not (_stored() & second)


def test_purging_old_logs_removes_stored_photos():
    u = _user("del4@example.com", "del4"); admin = _admin()
    before = _stored(); _upload(u, data=_jpeg(5))
    new = _stored() - before; assert len(new) == 1
    with app_module.app.app_context():
        pred = app_module.Prediction.query.order_by(app_module.Prediction.id.desc()).first()
        pred.created_at = datetime.utcnow() - timedelta(days=40); app_module.db.session.commit()
    admin.post("/admin/purge-logs")
    assert not (_stored() & new)


def test_replaced_profile_photo_is_removed():
    c = _user("prof@example.com", "prof"); folder = app_module.app.config["PROFILE_FOLDER"]
    def png():
        b = io.BytesIO(); Image.new("RGB", (32, 32), (200, 10, 10)).save(b, format="PNG"); b.seek(0); return b
    def send(): return c.post("/profile", data={"username": "prof", "email": "prof@example.com", "phone": "", "profile_image": (png(), "me.png")}, content_type="multipart/form-data")
    before = set(os.listdir(folder)); send(); first = set(os.listdir(folder)) - before; assert len(first) == 1
    send(); after = set(os.listdir(folder))
    assert not (first & after) and len(after - before) == 1 and "default.png" in after


# ---- accounts
def test_email_uniqueness_and_login_are_case_insensitive():
    c1 = _user("Case@example.com", "casea")
    c2 = app_module.app.test_client()
    r = c2.post("/register", data=dict(username="caseb", email="case@example.com", phone="", password="password123", confirm_password="password123"))
    assert r.status_code == 200                                    # stays on the form: duplicate refused
    with app_module.app.app_context():
        assert app_module.User.query.filter(app_module.func.lower(app_module.User.email) == "case@example.com").count() == 1
    assert c2.post("/login", data=dict(identifier="CASE@EXAMPLE.COM", password="password123")).status_code in (302, 303)


# ---- password-reset links
def test_reset_link_is_built_from_the_configured_public_url(client, monkeypatch):
    _user("rl@example.com", "rl")
    monkeypatch.setattr(app_module, "PUBLIC_BASE_URL", "https://leaf.example.org")
    with app_module.mail.record_messages() as outbox:
        client.post("/forgot_password", data=dict(reset_method="email", identifier_email="rl@example.com"), headers={"Host": "evil.example"})
    assert len(outbox) == 1
    assert re.search(r"https://leaf\.example\.org/reset_password/\S+", outbox[0].body) and "evil.example" not in outbox[0].body


def test_trusted_hosts_setting_rejects_foreign_hosts(client, monkeypatch):
    monkeypatch.setitem(app_module.app.config, "TRUSTED_HOSTS", ["localhost"])
    assert client.get("/login", headers={"Host": "evil.example"}).status_code == 400
    assert client.get("/login").status_code == 200


def test_reset_email_does_not_block_the_request(client, monkeypatch):
    _user("bg@example.com", "bg")
    done = threading.Event()
    def slow_send(msg): time.sleep(1.5); done.set()
    monkeypatch.setattr(app_module, "MAIL_SEND_ASYNC", True)
    monkeypatch.setattr(app_module.mail, "send", slow_send)
    t0 = time.time(); r = client.post("/forgot_password", data=dict(reset_method="email", identifier_email="bg@example.com"))
    assert r.status_code == 302 and time.time() - t0 < 1.0
    assert done.wait(5)


# ---- admin backup
def test_database_download_follows_the_configured_database():
    r = _admin().get("/admin/manual-backup")
    assert r.status_code == 200 and r.data[:15] == b"SQLite format 3"


# ---- model inference robustness
@pytest.mark.parametrize("value", ["abc", "1.5", "-1", "nan", ""])
def test_invalid_confidence_threshold_falls_back_to_default(value, monkeypatch, tmp_path):
    assert _parse_threshold(value) == DEFAULT_CONFIDENCE_THRESHOLD
    monkeypatch.setenv("CONFIDENCE_THRESHOLD", value)
    assert LeafClassifier(model_path=str(tmp_path / "missing.keras")).threshold == DEFAULT_CONFIDENCE_THRESHOLD


def test_valid_confidence_threshold_is_used(monkeypatch, tmp_path):
    monkeypatch.setenv("CONFIDENCE_THRESHOLD", "0.65")
    assert LeafClassifier(model_path=str(tmp_path / "missing.keras")).threshold == pytest.approx(0.65)


def test_sixteen_bit_png_is_scaled_like_the_eight_bit_version(tmp_path):
    rng = np.random.default_rng(0); arr = rng.integers(0, 255, (64, 64), dtype=np.uint8)
    Image.fromarray(arr).save(tmp_path / "g8.png")
    Image.fromarray(arr.astype(np.uint16) * 257).save(tmp_path / "g16.png")
    a, b = preprocess_file(str(tmp_path / "g8.png")).numpy(), preprocess_file(str(tmp_path / "g16.png")).numpy()
    assert b.max() <= 255 and np.abs(a - b).max() <= 1.0


# ---- wording and front-end consistency
BANNED = ["Trusted by 1000", "agronomists and support engineers", "SHA-256", "MLS-Policy-Hash", "Production-Ready", "Production-grade",
          "24/7", "MangoScan AI", "Build Authentication Token", "diagnostic team has received", "undergoes rigorous validation"]


def test_templates_make_no_unsupported_claims():
    hits = []
    for path in glob.glob(os.path.join(TEMPLATES, "*.html")):
        text = open(path, encoding="utf-8").read()
        hits += [(os.path.basename(path), b) for b in BANNED if b in text]
        hits += [(os.path.basename(path), "AI Pro") for _ in re.findall(r"\bAI Pro\b", text)]
    assert hits == []


def test_client_side_password_rule_matches_the_server():
    for name in ("register.html", "reset_password.html"):
        text = open(os.path.join(TEMPLATES, name), encoding="utf-8").read()
        assert "passVal.length >= 8" in text and "8+ Characters" in text


def test_chart_library_is_version_pinned():
    assert "chart.js@4" in open(os.path.join(TEMPLATES, "admin.html"), encoding="utf-8").read()
