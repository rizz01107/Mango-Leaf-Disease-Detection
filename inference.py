"""Model loading and prediction for MangoLeafScan AI.

This module contains no Flask code, so it can be tested and reused on its own
(for example by scripts/evaluate_model.py).

Pipeline (must match training, see notebooks/Mango_Leaf_Disease_Training.ipynb):
    image file -> decode to RGB -> bilinear resize to 224x224 -> float32 in the
    raw 0-255 range -> model.  The saved model rescales to [-1, 1] internally
    (MobileNetV2 preprocessing), so no manual scaling is done here.
"""
from __future__ import annotations

import json
import logging
import os
import tempfile
import zipfile
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import tensorflow as tf
from PIL import Image

logger = logging.getLogger("mangoleafscan.inference")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MODEL_PATH = os.path.join(BASE_DIR, "model", "mango_model_v3.keras")
DEFAULT_CLASSES_PATH = os.path.join(BASE_DIR, "model", "class_names.json")

IMAGE_SIZE = (224, 224)
MAX_PIXELS = 50_000_000          # refuse absurdly large images before decoding them
ALLOWED_EXTENSIONS = frozenset({"jpg", "jpeg", "png", "jfif", "webp", "bmp"})

# Class order used during training (alphabetical folder names). Used only if
# class_names.json cannot be read.
FALLBACK_CLASSES = (
    "Anthracnose", "Bacterial Canker", "Cutting Weevil", "Die Back",
    "Gall Midge", "Healthy", "Powdery Mildew", "Sooty Mould",
)

# The network has no "not a leaf" class. Top-1 softmax scores below this value are
# reported as "Other". This is a heuristic rejection rule, not a calibrated
# probability: random objects scored about 0.3-0.4 in manual checks.
DEFAULT_CONFIDENCE_THRESHOLD = 0.50
OTHER_LABEL = "Other"


def _parse_threshold(value, default=DEFAULT_CONFIDENCE_THRESHOLD) -> float:
    """Confidence threshold from a setting; an invalid or out-of-range value falls back to the default."""
    try:
        t = float(value)
    except (TypeError, ValueError):
        logger.warning("Invalid CONFIDENCE_THRESHOLD %r; using %.2f", value, default)
        return default
    if not (0.0 <= t <= 1.0):          # also rejects NaN
        logger.warning("CONFIDENCE_THRESHOLD %r is outside [0, 1]; using %.2f", value, default)
        return default
    return t


class ModelNotAvailableError(RuntimeError):
    """The model file is missing, unreadable, or incompatible."""


class InvalidImageError(ValueError):
    """The file could not be decoded as an image."""


@dataclass
class Prediction:
    label: str                      # class name, or "Other" if below the threshold
    confidence: float               # top-1 softmax score (not a calibrated probability)
    top_class: str                  # raw top-1 class before thresholding
    top3: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def rejected(self) -> bool:
        return self.label == OTHER_LABEL


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[-1].lower() in ALLOWED_EXTENSIONS


def load_class_names(path: str = DEFAULT_CLASSES_PATH) -> List[str]:
    try:
        with open(path, encoding="utf-8") as f:
            names = json.load(f)
        if not (isinstance(names, list) and all(isinstance(n, str) for n in names) and names):
            raise ValueError("class_names.json must be a non-empty list of strings")
        return names
    except Exception as exc:  # noqa: BLE001 - fall back, but say so
        logger.warning("Could not read class names from %s (%s); using built-in order.", path, exc)
        return list(FALLBACK_CLASSES)


def _strip_key(obj: Any, key: str) -> None:
    if isinstance(obj, dict):
        obj.pop(key, None)
        for value in obj.values():
            _strip_key(value, key)
    elif isinstance(obj, list):
        for value in obj:
            _strip_key(value, key)


def load_model_compat(path: str) -> tf.keras.Model:
    """Load a .keras model, tolerating configs written by a newer Keras.

    Models saved with newer Keras versions (e.g. in Colab) can contain layer-config
    fields such as ``quantization_config`` that older local Keras versions reject.
    In that case the field is removed from a temporary copy; weights are untouched.
    """
    try:
        return tf.keras.models.load_model(path, compile=False)
    except (TypeError, ValueError) as exc:
        if "quantization_config" not in str(exc):
            raise
    fd, tmp = tempfile.mkstemp(suffix=".keras")
    os.close(fd)
    try:
        with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "config.json":
                    cfg = json.loads(data)
                    _strip_key(cfg, "quantization_config")
                    data = json.dumps(cfg).encode()
                zout.writestr(item, data)
        return tf.keras.models.load_model(tmp, compile=False)
    finally:
        os.remove(tmp)


def preprocess_file(path: str) -> tf.Tensor:
    """Decode an image file to a (224, 224, 3) float32 tensor in the 0-255 range."""
    try:
        with Image.open(path) as probe:
            too_big = probe.size[0] * probe.size[1] > MAX_PIXELS
    except Exception:  # noqa: BLE001 - let TensorFlow decide whether the file is readable
        too_big = False
    if too_big:
        raise InvalidImageError(f"Image dimensions are too large: {os.path.basename(path)}")
    try:
        raw = tf.io.read_file(path)
        img = tf.io.decode_image(raw, channels=3, dtype=tf.uint8, expand_animations=False)   # uint8 also for 16-bit PNGs
    except Exception as exc:  # noqa: BLE001
        raise InvalidImageError(f"Unreadable image: {os.path.basename(path)}") from exc
    return tf.image.resize(img, IMAGE_SIZE)  # bilinear, float32


class LeafClassifier:
    """Wraps the trained model, the class list and the rejection threshold."""

    def __init__(
        self,
        model_path: Optional[str] = None,
        class_names_path: Optional[str] = None,
        threshold: Optional[float] = None,
    ) -> None:
        self.model_path = model_path or os.environ.get("MODEL_PATH", DEFAULT_MODEL_PATH)
        self.class_names = load_class_names(
            class_names_path or os.environ.get("CLASS_NAMES_PATH", DEFAULT_CLASSES_PATH)
        )
        self.threshold = (
            _parse_threshold(threshold) if threshold is not None
            else _parse_threshold(os.environ.get("CONFIDENCE_THRESHOLD", DEFAULT_CONFIDENCE_THRESHOLD))
        )
        self.model: Optional[tf.keras.Model] = None
        self.load_error: Optional[str] = None
        self._load()

    # -- loading -----------------------------------------------------------
    def _load(self) -> None:
        if not os.path.exists(self.model_path):
            self.load_error = f"Model file not found: {self.model_path}"
            logger.error(self.load_error)
            return
        try:
            tf.keras.backend.clear_session()
            model = load_model_compat(self.model_path)
        except Exception as exc:  # noqa: BLE001
            self.load_error = f"Model could not be loaded: {exc}"
            logger.error(self.load_error)
            return
        n_out = int(model.output_shape[-1])
        if n_out != len(self.class_names):
            self.load_error = (
                f"Model has {n_out} outputs but {len(self.class_names)} class names were loaded."
            )
            logger.error(self.load_error)
            return
        self.model = model
        logger.info("Model loaded from %s (%d classes)", self.model_path, n_out)

    @property
    def available(self) -> bool:
        return self.model is not None

    # -- prediction --------------------------------------------------------
    def predict_probabilities(self, batch: np.ndarray) -> np.ndarray:
        """Softmax outputs for a batch of shape (N, 224, 224, 3) in the 0-255 range."""
        if self.model is None:
            raise ModelNotAvailableError(self.load_error or "Model is not loaded")
        return self.model.predict(batch, verbose=0)

    def predict_file(self, path: str) -> Prediction:
        if self.model is None:
            raise ModelNotAvailableError(self.load_error or "Model is not loaded")
        img = preprocess_file(path)
        probs = self.predict_probabilities(tf.expand_dims(img, 0).numpy())[0]
        return self._to_prediction(probs)

    def _to_prediction(self, probs: Sequence[float]) -> Prediction:
        order = np.argsort(probs)[::-1]
        top = int(order[0])
        conf = float(probs[top])
        label = self.class_names[top] if conf >= self.threshold else OTHER_LABEL
        top3 = [{"class": self.class_names[int(i)], "score": float(probs[int(i)])} for i in order[:3]]
        return Prediction(label=label, confidence=conf, top_class=self.class_names[top], top3=top3)
