# Results

**Deployment model:** `model/mango_model_v3.keras` = experiment A_group_split_seed42. Verified test accuracy 99.07% on 648 images (see `README.md` Section 1).
**Research experiments:** six runs (A = group-aware split, B = random split; seeds 42, 1, 2). They are different experiments and are never merged. The text below is the report written by the Colab run itself (`docs/experiments/colab_bundle/RESULTS.md`), reproduced unchanged; independent re-computation of the test accuracy of every saved model matched it (`docs/experiments/colab_bundle/independent_verification.json`).

Notes added by the maintainer:
* "Test images with a near-identical training thumbnail" compares 16x16 grayscale thumbnails (cosine >= 0.99). It finds re-saved copies and burst shots, not zoomed or rotated copies.
* The calibration temperature reached the search bound (0.2) in four of six runs; the ECE after scaling is therefore not reliable evidence of good calibration.
* The latency figures were measured on a Colab Tesla T4 / 2-vCPU runtime and were not re-measured.
* The legacy model L0 (random split, 98.83%, `docs/experiments/L0_legacy_random_split_seed42/`) was trained with an earlier recipe; its weights are not shipped.

## Figure index (`docs/figures/`)
* Dataset: `images_per_class.png`, `groups_overview.png`, `split_distribution.png`, `class_vs_capture_date.png`, `shortcut_probe.png`, `dataset_samples.png`
* Leakage and seeds: `random_vs_group_comparison.png`, `fit_diagnosis.png`
* Per experiment `<ID>__`: `training_curves.png`, `confusion_matrix_test.png`, `per_class_metrics_test.png`
* Deployment model (`A_group_split_seed42__`): `confidence_histogram.png`, `reliability_diagram.png`, `gradcam.png`, `examples_correct.png`, `examples_wrong.png`, `top_confusions.png`, `inference_performance.png`

---
# Colab run report (unchanged)

# Results of this run

**Data.** 3979 images after removing 21 exact duplicate files, 8 classes. Estimated original photos (distinct base file names): 3699. Time-based groups: 501 (photos of one class at most 10 s apart). Groups are a proxy for leaf identity.
**Model.** MobileNetV2 (ImageNet weights), stage 1 up to 15 epochs, stage 2 up to 25 epochs, best epoch chosen by validation loss. TensorFlow 2.21.0.

## All runs

| Run | Train/val/test images | Train acc | Validation acc | **Test acc** (95% CI) | Test macro-F1 | Test weighted-F1 | Test ECE | Selected/run epochs |
|---|---|---|---|---|---|---|---|---|
| A_group_split_seed1 | 2743/621/615 | 99.96% | 97.58% | **100.00%** (99.4-100.0) | 1.0000 | 1.0000 | 0.056 | 36/40 |
| A_group_split_seed2 | 2730/623/626 | 99.96% | 99.20% | **99.68%** (98.8-99.9) | 0.9966 | 0.9968 | 0.064 | 28/34 |
| A_group_split_seed42 | 2724/607/648 | 100.00% | 100.00% | **99.07%** (98.0-99.6) | 0.9907 | 0.9907 | 0.064 | 40/40 |
| B_random_split_seed1 | 2785/597/597 | 100.00% | 100.00% | **99.83%** (99.1-100.0) | 0.9983 | 0.9983 | 0.049 | 37/40 |
| B_random_split_seed2 | 2785/597/597 | 100.00% | 100.00% | **100.00%** (99.4-100.0) | 1.0000 | 1.0000 | 0.052 | 39/40 |
| B_random_split_seed42 | 2785/597/597 | 100.00% | 100.00% | **100.00%** (99.4-100.0) | 1.0000 | 1.0000 | 0.055 | 38/40 |

* A = group-aware split, B = random image-level split. Validation numbers are optimistic because the validation split chose the best epoch. **Report the test column.**
* Over 3 group-aware run(s): test accuracy 99.58 (sd 0.47, n = 3) %, macro-F1 1.00 (sd 0.00, n = 3).
* Over 3 random-split run(s): test accuracy 99.94 (sd 0.10, n = 3) %, macro-F1 1.00 (sd 0.00, n = 3).
* Test images with a near-identical training thumbnail: random split 10.39 (sd 0.77, n = 3) %, group split 0.00 (sd 0.00, n = 3) %.

## Per-class test results (experiment A, seed 42)

| Class | Precision | Recall | F1 | Test images |
|---|---|---|---|---|
| Anthracnose | 1.0000 | 0.9231 | 0.9600 | 78 |
| Bacterial Canker | 0.9341 | 1.0000 | 0.9659 | 85 |
| Cutting Weevil | 1.0000 | 1.0000 | 1.0000 | 80 |
| Die Back | 1.0000 | 1.0000 | 1.0000 | 81 |
| Gall Midge | 1.0000 | 1.0000 | 1.0000 | 77 |
| Healthy | 1.0000 | 1.0000 | 1.0000 | 86 |
| Powdery Mildew | 1.0000 | 1.0000 | 1.0000 | 78 |
| Sooty Mould | 1.0000 | 1.0000 | 1.0000 | 83 |

Most common confusions:
  * Anthracnose -> Bacterial Canker: 6 test images (7.7% of the class)

Calibration (experiment A, test): ECE 0.064 before and 0.007 after temperature scaling (T = 0.20, fitted on validation).

## Inference (experiment A model, Tesla T4, 15360 MiB, Intel(R) Xeon(R) CPU @ 2.00GHz)

| Device | Single image, forward pass (ms) | Single image, end to end (ms) | Batch throughput (images/s) |
|---|---|---|---|
| GPU | 5.5 | 8.2 | 548.1 |
| CPU | 38.3 | 39.3 | 34.5 |

## Overfitting / underfitting diagnosis

| Run | Train acc | Validation acc | Test acc | Train-val gap (points) | Val-test gap (points) | Verdict |
|---|---|---|---|---|---|---|
| A_group_split_seed1 | 99.96% | 97.58% | 100.00% | +2.38 | -2.42 | no overfitting or underfitting signs |
| A_group_split_seed2 | 99.96% | 99.20% | 99.68% | +0.77 | -0.48 | no overfitting or underfitting signs |
| A_group_split_seed42 | 100.00% | 100.00% | 99.07% | +0.00 | +0.93 | no overfitting or underfitting signs |
| B_random_split_seed1 | 100.00% | 100.00% | 99.83% | +0.00 | +0.17 | no overfitting or underfitting signs |
| B_random_split_seed2 | 100.00% | 100.00% | 100.00% | +0.00 | +0.00 | no overfitting or underfitting signs |
| B_random_split_seed42 | 100.00% | 100.00% | 100.00% | +0.00 | +0.00 | no overfitting or underfitting signs |

Rules of thumb only (see the notebook). A model can show no sign of over- or underfitting on all splits of this dataset and still generalize poorly to new photos.

## Limitations
* **Dataset quality.** One public dataset from four orchards in one country, photographed with phone cameras, mostly on plain backgrounds. Labels were not re-checked here.
* **Session confounding.** Classes were photographed on only one to three dates each; background, lighting and camera cues that correlate with the class cannot be removed by any split of this dataset (see `dataset_shortcut_check.json`). High scores may partly reflect these cues.
* **Duplicates.** Exact duplicate files were removed. Near-duplicates (bursts, zoomed or rotated copies) remain; the group split reduces but cannot prove removal of leakage because groups are inferred from file-name time stamps, not leaf identities.
* **Split reliability.** Each test set has only a few hundred images; accuracy differences of about one point are within sampling noise. Random-split and group-split test sets are different images.
* **Generalization.** No external dataset or new field photos were tested. The model has no "not a leaf" class and its softmax score is not a calibrated probability.
* **Use.** Research prototype; not validated for agronomic decisions.

## How to describe this honestly
* "Test accuracy on a held-out set in which photos taken within 10 seconds of each other were never split across train and test (proxy grouping from file names)."
* Do not call validation accuracy test accuracy, and do not claim leakage was eliminated.

