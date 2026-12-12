# Results of this run

**Data.** 3979 images after removing 21 exact duplicate files, 8 classes. Estimated original photos (distinct base file names): 3699. Time-based groups: 501 (photos of one class at most 10 s apart). Groups are a proxy for leaf identity.
**Model.** MobileNetV2 (ImageNet weights), stage 1 up to 15 epochs, stage 2 up to 25 epochs, best epoch chosen by validation loss. TensorFlow 2.21.0.

## All runs

| Run | Train/val/test images | Train acc | Validation acc | **Test acc** (95% CI) | Test macro-F1 | Test weighted-F1 | Test ECE | Selected/run epochs |
|---|---|---|---|---|---|---|---|---|
| A_group_split_seed1 | 2743/621/615 | 99.96% | 97.42% | **100.00%** (99.4-100.0) | 1.0000 | 1.0000 | 0.056 | 36/40 |
| A_group_split_seed42 | 2724/607/648 | 100.00% | 100.00% | **99.07%** (98.0-99.6) | 0.9907 | 0.9907 | 0.065 | 40/40 |
| B_random_split_seed1 | 2785/597/597 | 100.00% | 100.00% | **99.83%** (99.1-100.0) | 0.9983 | 0.9983 | 0.049 | 37/40 |
| B_random_split_seed42 | 2785/597/597 | 100.00% | 100.00% | **100.00%** (99.4-100.0) | 1.0000 | 1.0000 | 0.055 | 38/40 |

* A = group-aware split, B = random image-level split. Validation numbers are optimistic because the validation split chose the best epoch. **Report the test column.**
* Over 2 group-aware run(s): test accuracy 99.54 (sd 0.65, n = 2) %, macro-F1 1.00 (sd 0.01, n = 2).
* Over 2 random-split run(s): test accuracy 99.92 (sd 0.12, n = 2) %, macro-F1 1.00 (sd 0.00, n = 2).
* Test images with a near-identical training thumbnail: random split 10.72 (sd 0.71, n = 2) %, group split 0.00 (sd 0.00, n = 2) %.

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

Calibration (experiment A, test): ECE 0.065 before and 0.006 after temperature scaling (T = 0.50, fitted on validation).

## Inference (experiment A model, Tesla T4, 15360 MiB, Intel(R) Xeon(R) CPU @ 2.00GHz)

| Device | Single image, forward pass (ms) | Single image, end to end (ms) | Batch throughput (images/s) |
|---|---|---|---|
| GPU | 167.0 | 161.6 | 253.8 |
| CPU | 254.2 | 261.0 | 32.7 |

## Limitations
* **Dataset quality.** One public dataset from four orchards in one country, photographed with phone cameras, mostly on plain backgrounds. Labels were not re-checked here.
* **Duplicates.** Exact duplicate files were removed. Near-duplicates (bursts, zoomed or rotated copies) remain; the group split reduces but cannot prove removal of leakage because groups are inferred from file-name time stamps, not leaf identities.
* **Split reliability.** Each test set has only a few hundred images; accuracy differences of about one point are within sampling noise. Random-split and group-split test sets are different images.
* **Generalization.** No external dataset or new field photos were tested. The model has no "not a leaf" class and its softmax score is not a calibrated probability.
* **Use.** Research prototype; not validated for agronomic decisions.

## How to describe this honestly
* "Test accuracy on a held-out set in which photos taken within 10 seconds of each other were never split across train and test (proxy grouping from file names)."
* Do not call validation accuracy test accuracy, and do not claim leakage was eliminated.

