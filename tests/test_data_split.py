import os

import numpy as np
from PIL import Image

from common import index_dataset, split_dataset


def _make_dataset(root, per_class=20, classes=("A", "B", "C")):
    rng = np.random.default_rng(1)
    for c in classes:
        os.makedirs(os.path.join(root, c))
        for i in range(per_class):
            Image.fromarray(rng.integers(0, 255, (16, 16, 3), dtype=np.uint8)).save(os.path.join(root, c, f"{i}.png"))
    # one exact duplicate file
    with open(os.path.join(root, "A", "0.png"), "rb") as src, open(os.path.join(root, "A", "dup.png"), "wb") as dst:
        dst.write(src.read())


def test_index_removes_exact_duplicates_and_sorts_classes(tmp_path):
    _make_dataset(str(tmp_path))
    paths, labels, classes, dups = index_dataset(str(tmp_path))
    assert classes == ["A", "B", "C"] and dups == 1 and len(paths) == 60


def test_split_is_stratified_disjoint_and_deterministic(tmp_path):
    _make_dataset(str(tmp_path))
    paths, labels, _, _ = index_dataset(str(tmp_path))
    a = split_dataset(paths, labels, seed=42)
    b = split_dataset(paths, labels, seed=42)
    assert sum(len(v[1]) for v in a.values()) == len(paths)
    sets = [set(v[0]) for v in a.values()]
    assert not (sets[0] & sets[1]) and not (sets[0] & sets[2]) and not (sets[1] & sets[2])
    for k in a:
        assert list(a[k][0]) == list(b[k][0])
        assert set(a[k][1]) == {0, 1, 2}


def test_split_from_manifest_roundtrip(tmp_path):
    import csv
    from common import split_from_manifest
    _make_dataset(str(tmp_path))
    paths, labels, _, _ = index_dataset(str(tmp_path))
    sp = split_dataset(paths, labels, seed=42)
    key = {"train": "train", "validation": "val", "test": "test"}
    rel = {p: s for s, (ps, _) in sp.items() for p in ps}
    man = tmp_path / "manifest.csv"
    with open(man, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["file", "class", "group_id", "random_split", "group_split"])
        for p in paths:
            w.writerow([os.path.relpath(p, str(tmp_path)), "x", 0, key[rel[p]], key[rel[p]]])
    out = split_from_manifest(paths, str(man), str(tmp_path), "group_split")
    for s in ("train", "validation", "test"):
        assert set(out[s][0]) == set(sp[s][0])
