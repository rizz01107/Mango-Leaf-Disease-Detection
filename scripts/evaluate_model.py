#!/usr/bin/env python3
"""Evaluate the saved model on the held-out splits of a MangoLeafBD-style dataset.

Example:
    python scripts/evaluate_model.py --data-dir path/to/MangoLeafBD --out-dir results

The dataset folder must contain one sub-folder per class. The split (seed 42) is the
same one used in the training notebook, so the "test" numbers are the numbers for
images that were not used for training or for model selection.

Note: the split is at image level. MangoLeafBD contains zoomed/rotated copies of the
same physical leaves, so this is NOT a leaf-disjoint evaluation (see README, Limitations).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tensorflow as tf  # noqa: E402
from sklearn.metrics import (accuracy_score, classification_report, confusion_matrix,  # noqa: E402
                             precision_recall_fscore_support)

from common import index_dataset, split_dataset, split_from_manifest  # noqa: E402
from inference import DEFAULT_CLASSES_PATH, DEFAULT_MODEL_PATH, LeafClassifier, preprocess_file  # noqa: E402


def load_batch(paths):
    return np.stack([preprocess_file(p).numpy() for p in paths])


def predict_all(clf: LeafClassifier, paths, batch_size: int):
    probs = []
    for i in range(0, len(paths), batch_size):
        probs.append(clf.predict_probabilities(load_batch(paths[i:i + batch_size])))
    return np.concatenate(probs)


def expected_calibration_error(probs: np.ndarray, y: np.ndarray, bins: int = 10) -> float:
    conf, pred = probs.max(1), probs.argmax(1)
    correct = (pred == y).astype(float)
    edges = np.linspace(0, 1, bins + 1)
    ece = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            ece += m.mean() * abs(correct[m].mean() - conf[m].mean())
    return float(ece)


def split_metrics(probs, y, class_names):
    pred = probs.argmax(1)
    labels = list(range(len(class_names)))
    p, r, f, s = precision_recall_fscore_support(y, pred, labels=labels, zero_division=0)
    _, _, f_w, _ = precision_recall_fscore_support(y, pred, average="weighted", zero_division=0)
    mp, mr, mf, _ = precision_recall_fscore_support(y, pred, average="macro", zero_division=0)
    return {
        "n_images": int(len(y)),
        "accuracy": float(accuracy_score(y, pred)),
        "n_correct": int((pred == y).sum()),
        "macro_precision": float(mp), "macro_recall": float(mr),
        "macro_f1": float(mf), "weighted_f1": float(f_w),
        "ece_10_bins": expected_calibration_error(probs, y),
        "mean_confidence": float(probs.max(1).mean()),
        "per_class": {
            c: {"precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i]), "support": int(s[i])}
            for i, c in enumerate(class_names)
        },
        "confusion_matrix": confusion_matrix(y, pred, labels=labels).tolist(),
    }


def plot_confusion(cm, class_names, title, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    cm = np.array(cm)
    fig, ax = plt.subplots(figsize=(8.5, 7))
    im = ax.imshow(cm, cmap="Greens")
    ax.set_xticks(range(len(class_names)), class_names, rotation=45, ha="right")
    ax.set_yticks(range(len(class_names)), class_names)
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(j, i, int(cm[i, j]), ha="center", va="center",
                    color="white" if cm[i, j] > cm.max() / 2 else "black", fontsize=9)
    ax.set_xlabel("Predicted"); ax.set_ylabel("Actual"); ax.set_title(title)
    fig.colorbar(im, ax=ax, fraction=0.046); fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", required=True, help="Dataset folder with one sub-folder per class")
    ap.add_argument("--model", default=DEFAULT_MODEL_PATH)
    ap.add_argument("--class-names", default=DEFAULT_CLASSES_PATH)
    ap.add_argument("--out-dir", default=os.path.join(ROOT, "results"))
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--batch-size", type=int, default=32)
    ap.add_argument("--splits", nargs="+", default=["train", "validation", "test"],
                    choices=["train", "validation", "test"])
    ap.add_argument("--no-dedupe", action="store_true", help="Keep exact duplicate files (not what training used)")
    ap.add_argument("--manifest", help="split_manifest_seed*.csv written by the training notebook. Use it to evaluate a model "
                                       "on the split it was trained with (needed for group-split models)")
    ap.add_argument("--split-column", default="group_split", choices=["group_split", "random_split"],
                    help="Manifest column to use (default: group_split)")
    args = ap.parse_args()

    clf = LeafClassifier(model_path=args.model, class_names_path=args.class_names)
    if not clf.available:
        print(f"ERROR: {clf.load_error}", file=sys.stderr)
        return 2

    paths, labels, folder_classes, dups = index_dataset(args.data_dir, dedupe=not args.no_dedupe)
    if folder_classes != clf.class_names:
        print("ERROR: class folders do not match the model's class order:\n"
              f"  folders: {folder_classes}\n  model:   {clf.class_names}", file=sys.stderr)
        return 3
    if args.manifest:
        raw = split_from_manifest(paths, args.manifest, args.data_dir, args.split_column)
        splits = {k: (p, labels[idx]) for k, (p, idx) in raw.items()}
        split_desc = f"manifest {os.path.basename(args.manifest)}, column {args.split_column}"
    else:
        splits = split_dataset(paths, labels, seed=args.seed)
        split_desc = "stratified 70/15/15, image-level (not leaf-disjoint), seed %d" % args.seed
    os.makedirs(args.out_dir, exist_ok=True)

    results = {
        "dataset": {
            "path_name": os.path.basename(os.path.normpath(args.data_dir)),
            "classes": clf.class_names,
            "n_images_after_dedupe": int(len(paths)),
            "n_exact_duplicates_removed": int(dups),
            "class_counts": {c: int((labels == i).sum()) for i, c in enumerate(clf.class_names)},
            "split": split_desc,
            "seed": args.seed,
            "split_sizes": {k: int(len(v[1])) for k, v in splits.items()},
        },
        "model": {
            "file": os.path.basename(args.model),
            "size_mb": round(os.path.getsize(args.model) / 1e6, 2),
            "md5": hashlib.md5(open(args.model, "rb").read()).hexdigest(),
            "parameters": int(clf.model.count_params()),
            "input_shape": [int(d) for d in clf.model.input_shape[1:]],
        },
        "environment": {"python": platform.python_version(), "tensorflow": tf.__version__,
                        "keras": tf.keras.__version__, "platform": platform.platform(),
                        "cpu_count": os.cpu_count()},
        "splits": {},
    }

    test_probs = None
    for name in args.splits:
        p, y = splits[name]
        t0 = time.time()
        probs = predict_all(clf, p, args.batch_size)
        m = split_metrics(probs, y, clf.class_names)
        m["wall_seconds_incl_image_loading"] = round(time.time() - t0, 1)
        results["splits"][name] = m
        print(f"{name:11s} n={m['n_images']:5d}  accuracy={m['accuracy']*100:6.2f}%  "
              f"macro-F1={m['macro_f1']:.4f}  weighted-F1={m['weighted_f1']:.4f}  ECE={m['ece_10_bins']:.4f}")
        if name == "test":
            test_probs = probs
            y_te, p_te = y, p

    if test_probs is not None:
        pred = test_probs.argmax(1)
        with open(os.path.join(args.out_dir, "test_predictions.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["file", "true_class", "predicted_class", "confidence", "correct"])
            for path, yt, pr, pb in zip(p_te, y_te, pred, test_probs):
                w.writerow([os.path.relpath(path, args.data_dir), clf.class_names[yt],
                            clf.class_names[pr], f"{pb.max():.4f}", int(yt == pr)])
        with open(os.path.join(args.out_dir, "test_per_class_metrics.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["class", "precision", "recall", "f1", "support"])
            for c, v in results["splits"]["test"]["per_class"].items():
                w.writerow([c, f"{v['precision']:.4f}", f"{v['recall']:.4f}", f"{v['f1']:.4f}", v["support"]])
        with open(os.path.join(args.out_dir, "test_classification_report.txt"), "w") as f:
            f.write(classification_report(y_te, pred, target_names=clf.class_names, digits=4))
        plot_confusion(results["splits"]["test"]["confusion_matrix"], clf.class_names,
                       f"Confusion matrix, test set ({results['splits']['test']['accuracy']*100:.2f}% accuracy)",
                       os.path.join(args.out_dir, "test_confusion_matrix.png"))

        # single-image latency (batch of 1, warm model; depends heavily on the machine)
        sample = load_batch(p_te[:1])
        clf.predict_probabilities(sample)
        times = []
        for _ in range(30):
            t0 = time.perf_counter(); clf.predict_probabilities(sample); times.append((time.perf_counter() - t0) * 1000)
        results["latency_ms_batch1"] = {"median": round(float(np.median(times)), 1),
                                        "p95": round(float(np.percentile(times, 95)), 1),
                                        "note": "model forward pass only, this machine, 30 runs"}

    with open(os.path.join(args.out_dir, "metrics.json"), "w") as f:
        json.dump(results, f, indent=2)
    print(f"Saved results to {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
