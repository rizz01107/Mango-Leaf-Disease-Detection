import json
import os

import numpy as np
import pytest

from inference import (DEFAULT_CLASSES_PATH, FALLBACK_CLASSES, IMAGE_SIZE, OTHER_LABEL,
                       InvalidImageError, LeafClassifier, ModelNotAvailableError,
                       _strip_key, allowed_file, load_class_names, preprocess_file)

EXPECTED_CLASSES = ["Anthracnose", "Bacterial Canker", "Cutting Weevil", "Die Back",
                    "Gall Midge", "Healthy", "Powdery Mildew", "Sooty Mould"]


def test_class_names_file_has_training_order():
    with open(DEFAULT_CLASSES_PATH, encoding="utf-8") as f:
        assert json.load(f) == EXPECTED_CLASSES
    assert list(FALLBACK_CLASSES) == EXPECTED_CLASSES


def test_unreadable_class_file_falls_back(tmp_path):
    assert load_class_names(str(tmp_path / "missing.json")) == EXPECTED_CLASSES


def test_model_output_matches_class_count(classifier):
    assert classifier.model.output_shape == (None, len(EXPECTED_CLASSES))
    assert classifier.model.input_shape == (None, 224, 224, 3)
    assert classifier.class_names == EXPECTED_CLASSES


def test_preprocess_shape_dtype_and_range(leaf_image):
    t = preprocess_file(leaf_image).numpy()
    assert t.shape == IMAGE_SIZE + (3,)
    assert t.dtype == np.float32
    assert 0.0 <= t.min() and t.max() <= 255.0   # raw pixel range; model rescales internally


def test_preprocess_rejects_corrupt_file(tmp_path):
    bad = tmp_path / "bad.jpg"
    bad.write_bytes(b"this is not an image")
    with pytest.raises(InvalidImageError):
        preprocess_file(str(bad))


def test_predict_file_output_format(classifier, leaf_image):
    pred = classifier.predict_file(leaf_image)
    assert pred.label in EXPECTED_CLASSES + [OTHER_LABEL]
    assert 0.0 <= pred.confidence <= 1.0
    assert pred.top_class in EXPECTED_CLASSES
    assert len(pred.top3) == 3
    scores = [d["score"] for d in pred.top3]
    assert scores == sorted(scores, reverse=True)
    assert scores[0] == pytest.approx(pred.confidence)


def test_probabilities_sum_to_one(classifier, leaf_image):
    batch = np.expand_dims(preprocess_file(leaf_image).numpy(), 0)
    probs = classifier.predict_probabilities(batch)
    assert probs.shape == (1, len(EXPECTED_CLASSES))
    assert probs.sum() == pytest.approx(1.0, abs=1e-4)


def test_threshold_of_one_rejects_everything(leaf_image):
    clf = LeafClassifier(threshold=1.0)
    if not clf.available:
        pytest.skip("model not available")
    pred = clf.predict_file(leaf_image)
    assert pred.label == OTHER_LABEL and pred.rejected
    assert pred.top_class in EXPECTED_CLASSES


def test_missing_model_is_reported_not_raised(tmp_path, leaf_image):
    clf = LeafClassifier(model_path=str(tmp_path / "nope.keras"))
    assert not clf.available and "not found" in clf.load_error
    with pytest.raises(ModelNotAvailableError):
        clf.predict_file(leaf_image)


def test_corrupt_model_file_is_reported_not_raised(tmp_path):
    bad = tmp_path / "bad.keras"
    bad.write_bytes(os.urandom(2048))
    clf = LeafClassifier(model_path=str(bad))
    assert not clf.available and clf.load_error


def test_class_count_mismatch_is_rejected(tmp_path):
    names = tmp_path / "three.json"
    names.write_text(json.dumps(["a", "b", "c"]))
    clf = LeafClassifier(class_names_path=str(names))
    if not os.path.exists(clf.model_path):
        pytest.skip("model not available")
    assert not clf.available and "outputs" in clf.load_error


def test_allowed_file():
    assert allowed_file("leaf.JPG") and allowed_file("a.b.png")
    assert not allowed_file("notes.txt") and not allowed_file("noextension")


def test_strip_key_removes_nested_quantization_config():
    cfg = {"layers": [{"config": {"units": 8, "quantization_config": None}}], "quantization_config": 1}
    _strip_key(cfg, "quantization_config")
    assert "quantization_config" not in json.dumps(cfg) and cfg["layers"][0]["config"]["units"] == 8
