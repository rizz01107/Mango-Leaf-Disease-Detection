"""Test configuration. The environment is prepared before app.py is imported so that
tests use a throw-away database and upload folder instead of the real ones."""
import os
import sys
import tempfile

import numpy as np
import pytest
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

_tmp = tempfile.mkdtemp(prefix="mangoleafscan_test_")
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_tmp, "test.db").replace("\\", "/")
os.environ["UPLOAD_FOLDER"] = os.path.join(_tmp, "uploads")
os.environ["ADMIN_PASSWORD"] = "test-admin-password"
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
os.environ["MAIL_SEND_ASYNC"] = "0"          # e-mails are sent inside the request so that tests can capture them
os.environ["RATELIMIT_ENABLED"] = "1"      # limiter is created enabled; the fixture below switches it off except in the rate-limit test


@pytest.fixture(scope="session")
def classifier():
    from inference import LeafClassifier
    clf = LeafClassifier()
    if not clf.available:
        pytest.skip(f"model not available: {clf.load_error}")
    return clf


@pytest.fixture()
def leaf_image(tmp_path):
    """A synthetic 320x240 RGB JPEG (a green-ish noise image, not a real leaf)."""
    rng = np.random.default_rng(0)
    arr = rng.integers(0, 255, (240, 320, 3), dtype=np.uint8)
    arr[..., 1] = np.clip(arr[..., 1] + 60, 0, 255)
    path = tmp_path / "synthetic.jpg"
    Image.fromarray(arr).save(path)
    return str(path)


@pytest.fixture(autouse=True)
def _limiter_off():
    app_mod = sys.modules.get("app")
    if app_mod is not None:
        app_mod.limiter.enabled = False
        app_mod.app.extensions["mail"].suppress = True      # tests must never open an SMTP connection
    yield
    if app_mod is not None:
        app_mod.limiter.enabled = False
        app_mod.app.extensions["mail"].suppress = True
