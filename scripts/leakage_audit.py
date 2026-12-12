#!/usr/bin/env python3
"""Estimate how much the image-level test split overlaps with the training split.

MangoLeafBD contains about 1,800 distinct leaves; the remaining images are zoomed or
rotated copies (dataset documentation). A random image-level split therefore puts
copies of the same leaf on both sides. This script measures that overlap in two ways
and reports test accuracy by "novelty" of the test image:

1. Pixel near-duplicates: cosine similarity of 16x16 grayscale thumbnails
   (catches re-saved files and burst photos, not rotated/zoomed copies).
2. Embedding similarity: cosine similarity of the model's pooled features
   (more tolerant to rotation and zoom; a similar image is not proof of the same leaf).

These are diagnostics, not a leaf-disjoint evaluation. A proper fix is a group-aware
split with leaf identifiers (not provided by the dataset) and re-training.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tensorflow as tf  # noqa: E402
from PIL import Image  # noqa: E402

from common import index_dataset, split_dataset, split_from_manifest  # noqa: E402
from inference import DEFAULT_CLASSES_PATH, DEFAULT_MODEL_PATH, LeafClassifier, preprocess_file  # noqa: E402


def thumb(path: str) -> np.ndarray:
    a = np.asarray(Image.open(path).convert("L").resize((16, 16), Image.BILINEAR), dtype=np.float32).ravel()
    a = a - a.mean()
    return a / (np.linalg.norm(a) + 1e-6)


def embeddings(clf: LeafClassifier, paths, batch: int = 32) -> np.ndarray:
    pool = next(l for l in clf.model.layers if isinstance(l, tf.keras.layers.GlobalAveragePooling2D))
    feat_model = tf.keras.Model(clf.model.input, pool.output)
    out = []
    for i in range(0, len(paths), batch):
        x = np.stack([preprocess_file(p).numpy() for p in paths[i:i + batch]])
        out.append(feat_model.predict(x, verbose=0))
    f = np.concatenate(out)
    return f / (np.linalg.norm(f, axis=1, keepdims=True) + 1e-8)


def acc(mask, correct):
    n = int(mask.sum())
    return {"n": n, "accuracy": (float(correct[mask].mean()) if n else None),
            "errors": int((~correct[mask]).sum()) if n else 0}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--model", default=DEFAULT_MODEL_PATH)
    ap.add_argument("--class-names", default=DEFAULT_CLASSES_PATH)
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "leakage_audit.json"))
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--manifest", help="split_manifest_seed*.csv from the training notebook (use for group-split models)")
    ap.add_argument("--split-column", default="group_split", choices=["group_split", "random_split"])
    args = ap.parse_args()

    clf = LeafClassifier(model_path=args.model, class_names_path=args.class_names)
    if not clf.available:
        print(f"ERROR: {clf.load_error}", file=sys.stderr); return 2
    paths, labels, _, dups = index_dataset(args.data_dir)
    if args.manifest:
        raw = split_from_manifest(paths, args.manifest, args.data_dir, args.split_column)
        sp = {k: (p, labels[idx]) for k, (p, idx) in raw.items()}
    else:
        sp = split_dataset(paths, labels, args.seed)
    p_tr, y_tr = sp["train"]; p_te, y_te = sp["test"]

    probs = np.concatenate([clf.predict_probabilities(np.stack([preprocess_file(p).numpy() for p in p_te[i:i+32]]))
                            for i in range(0, len(p_te), 32)])
    correct = probs.argmax(1) == y_te

    # 1. pixel near-duplicates
    S = np.stack([thumb(p) for p in p_te]) @ np.stack([thumb(p) for p in p_tr]).T
    pix = S.max(1)
    res = {"exact_duplicate_files_removed_before_split": int(dups), "n_test": int(len(p_te)),
           "pixel_near_duplicates": {}, "embedding": {}}
    for t in (0.99, 0.97, 0.95):
        m = pix >= t
        res["pixel_near_duplicates"][f"cos>={t}"] = {
            "test_images_with_train_twin": int(m.sum()),
            "share": round(float(m.mean()), 4),
            "accuracy_on_those": acc(m, correct)["accuracy"],
            "accuracy_on_rest": acc(~m, correct),
        }

    # 2. embedding similarity
    sim = (embeddings(clf, p_te) @ embeddings(clf, p_tr).T).max(1)
    order = np.argsort(sim)
    terc = np.array_split(order, 3)
    names = ["least similar third", "middle third", "most similar third"]
    res["embedding"]["max_cosine_to_train"] = {
        "min": round(float(sim.min()), 4), "median": round(float(np.median(sim)), 4), "max": round(float(sim.max()), 4)}
    res["embedding"]["accuracy_by_novelty"] = {}
    for nm, idx in zip(names, terc):
        mask = np.zeros(len(sim), bool); mask[idx] = True
        r = acc(mask, correct); r["similarity_range"] = [round(float(sim[idx].min()), 4), round(float(sim[idx].max()), 4)]
        res["embedding"]["accuracy_by_novelty"][nm] = r
    res["note"] = ("Diagnostics only. Similar images are not proof of the same leaf, and few errors "
                   "(7 on 597) make the per-group accuracies statistically weak.")

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    json.dump(res, open(args.out, "w"), indent=2)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
