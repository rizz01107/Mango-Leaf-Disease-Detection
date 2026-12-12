"""Shared helpers: dataset indexing and the deterministic 70/15/15 split.

The split logic is identical to the training notebook
(notebooks/Mango_Leaf_Disease_Training.ipynb, sections 3-4), so evaluating the saved
model here reproduces the held-out test set that was never used for model selection.
"""
from __future__ import annotations

import hashlib
import os
from typing import Dict, List, Tuple

import numpy as np
from sklearn.model_selection import train_test_split

EXTENSIONS = (".jpg", ".jpeg", ".png")


def index_dataset(data_dir: str, dedupe: bool = True) -> Tuple[np.ndarray, np.ndarray, List[str], int]:
    """Return (paths, labels, class_names, n_exact_duplicates_removed).

    Class names are the sorted sub-folder names (the order used in training).
    Files are visited in sorted order; exact duplicates (same MD5) are dropped.
    """
    class_names = sorted(
        d for d in os.listdir(data_dir)
        if os.path.isdir(os.path.join(data_dir, d)) and not d.startswith((".", "__"))
    )
    if not class_names:
        raise FileNotFoundError(f"No class folders found in {data_dir}")
    paths, labels, seen, dups = [], [], set(), 0
    for idx, name in enumerate(class_names):
        folder = os.path.join(data_dir, name)
        for fname in sorted(os.listdir(folder)):
            if not fname.lower().endswith(EXTENSIONS):
                continue
            path = os.path.join(folder, fname)
            if dedupe:
                with open(path, "rb") as f:
                    digest = hashlib.md5(f.read()).hexdigest()
                if digest in seen:
                    dups += 1
                    continue
                seen.add(digest)
            paths.append(path)
            labels.append(idx)
    return np.array(paths), np.array(labels), class_names, dups


def split_dataset(paths: np.ndarray, labels: np.ndarray, seed: int = 42) -> Dict[str, Tuple[np.ndarray, np.ndarray]]:
    """Stratified 70 / 15 / 15 split (train / validation / test)."""
    p_tr, p_tmp, y_tr, y_tmp = train_test_split(paths, labels, test_size=0.30, stratify=labels, random_state=seed)
    p_va, p_te, y_va, y_te = train_test_split(p_tmp, y_tmp, test_size=0.50, stratify=y_tmp, random_state=seed)
    return {"train": (p_tr, y_tr), "validation": (p_va, y_va), "test": (p_te, y_te)}


def split_from_manifest(paths: np.ndarray, manifest_csv: str, data_dir: str, column: str) -> Dict[str, Tuple[np.ndarray, np.ndarray]]:
    """Use a split saved by the training notebook (split_manifest_seed*.csv).

    `column` is "group_split" or "random_split". Every dataset file must appear in the manifest,
    otherwise the dataset differs from the one used in training and an error is raised.
    Returns the same structure as split_dataset (labels are looked up by position in `paths`).
    """
    import csv
    with open(manifest_csv, newline="", encoding="utf-8") as f:
        rows = {r["file"].replace("\\", "/"): r[column] for r in csv.DictReader(f)}
    rel = [os.path.relpath(p, data_dir).replace("\\", "/") for p in paths]
    missing = [r for r in rel if r not in rows]
    if missing:
        raise ValueError(f"{len(missing)} dataset files are not in the manifest (first: {missing[0]})")
    names = {"train": "train", "val": "validation", "test": "test"}
    out = {}
    for key, split in names.items():
        idx = np.array([i for i, r in enumerate(rel) if rows[r] == key])
        out[split] = (paths[idx], idx)
    return out
