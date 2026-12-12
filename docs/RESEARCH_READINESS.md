# Research-readiness assessment

## What the project supports today
* A **working, tested prototype** (web application plus classifier) and a **reproducible evaluation workflow** (Colab notebook, split manifest, evaluation scripts, tests).
* A **careful evaluation case study** on a public dataset: group-aware vs random split over three seeds, an independent re-computation of every reported number, and two diagnostics showing that the dataset contains non-disease cues (class tied to capture date; a colour-statistics random forest reaches about 90% on the same split).
* Honest engineering: errors found and fixed (class-count and scaling mismatch between app and model, hard-coded secrets, missing CSRF, advice text with product names and doses).

## What it does not support yet
* **No novelty claim.** No literature review was done in this work. Mango-leaf classification on MangoLeafBD with very high accuracy is common, so a high accuracy by itself is not a contribution.
* **No generalization claim.** No external dataset or independently collected field images were tested.
* **No statistical claims** beyond 95% Wilson intervals; with a few hundred test images and a handful of errors, differences of about one point are noise.
* The group split is a **time-stamp proxy** for leaf identity, not verified leaf-level grouping.

## What would make it a stronger research contribution (proposed, not done)
1. **External validation:** train on MangoLeafBD and test on a different mango dataset (after a duplicate check, see `notebooks/MangoLeafScan_Cross_Dataset_Check.ipynb`) and on your own photos from other trees and days. This is the single most valuable experiment.
2. **Session-aware evaluation:** if capture metadata allows, hold out whole sessions per class; train models that are less able to use background and colour shortcuts (background masking, strong colour augmentation) and compare.
3. **Baselines:** a small CNN and one more backbone on the same splits, several seeds, confidence intervals.
4. **Open-set handling and calibration:** an explicit "other plant / not a leaf" class or an out-of-distribution score, evaluated on non-leaf images; proper calibration with a wider temperature search.
5. **Failure and explainability analysis:** the Anthracnose-vs-Bacterial-Canker confusions with Grad-CAM, and a literature review before claiming anything new.

## How to describe the project (honest wording)
"Transfer-learning classifier (MobileNetV2) for eight mango leaf classes on MangoLeafBD with a Flask web application. On a group-aware held-out test set (648 images) it reaches 99.07% accuracy; I show that the dataset contains session and background cues, and report the result as an upper-end estimate for this dataset rather than a measure of field performance. Code, split manifests, tests and an independent re-computation of all reported numbers are public."

Do not write: state-of-the-art, validated in the field, deployed, published, or that leakage was eliminated.

## Funding and programme search
Not done here. Identifying fully funded Master's programmes and research positions requires checking each official page for eligibility, funding, deadlines and application links; do that as a separate step with the project summary above.
