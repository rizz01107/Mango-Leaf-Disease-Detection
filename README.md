# MangoLeafScan AI: Mango Leaf Disease Detection

A Flask web application and a MobileNetV2 image classifier that suggests one of eight mango leaf classes (seven diseases or pests, and healthy) from a single photograph, with a confidence score and general guidance. It is the final-year project of Muhammad Rizwan (BS Artificial Intelligence).

> **Research prototype.** The output is not a diagnosis and not a replacement for an agricultural expert. The confidence score is the model's own score, not a calibrated probability. All results below are for the MangoLeafBD dataset only; performance on other orchards, cultivars, cameras and lighting has **not** been tested.

## 1. Selected deployment model and its verified results

The web application uses one model: `model/mango_model_v3.keras`, which is the model of experiment **A_group_split_seed42** (group-aware split, seed 42). It was chosen because it is the pre-declared primary experiment of the final training notebook, **not** because of its test score. The previous model of this project (experiment L0, random split, 98.83% test accuracy) is no longer shipped; its metrics are kept in `docs/experiments/L0_legacy_random_split_seed42/`.

| Item | Value |
|---|---|
| Architecture | MobileNetV2 (ImageNet weights), global average pooling, dropout 0.3, dense 8 + softmax; augmentation and [-1, 1] rescaling are layers inside the model |
| Input / output | 224x224 RGB, raw 0-255 pixels / 8 class scores |
| Parameters / file | 2,268,232 / 23.3 MB (MD5 `32ed06994159a79bcdb462171c911578`) |
| Training | up to 15 epochs head + 25 epochs fine-tuning, best epoch by validation loss, label smoothing 0.05 |
| Split | group-aware 70/15/15: 2724 train / 607 validation / 648 test images (`results/split_manifest_seed42.csv`) |

**Verified results** (re-computed from the saved model, the dataset and the split manifest with `scripts/evaluate_model.py`; they match the Colab report exactly):

| Split | Images | Accuracy | Macro-F1 | Weighted-F1 | Note |
|---|---|---|---|---|---|
| Train | 2724 | 100.00% | 1.0000 | 1.0000 | no augmentation |
| Validation | 607 | 100.00% | 1.0000 | 1.0000 | used for early stopping and best-epoch selection, so optimistic |
| **Test** | **648** | **99.07%** (642/648; 95% CI 98.0-99.6%) | **0.9907** | **0.9907** | never used for training or selection |

Per-class test results:

| Class | Precision | Recall | F1 | Images |
|---|---|---|---|---|
| Anthracnose | 1.0000 | 0.9231 | 0.9600 | 78 |
| Bacterial Canker | 0.9341 | 1.0000 | 0.9659 | 85 |
| Cutting Weevil | 1.0000 | 1.0000 | 1.0000 | 80 |
| Die Back | 1.0000 | 1.0000 | 1.0000 | 81 |
| Gall Midge | 1.0000 | 1.0000 | 1.0000 | 77 |
| Healthy | 1.0000 | 1.0000 | 1.0000 | 86 |
| Powdery Mildew | 1.0000 | 1.0000 | 1.0000 | 78 |
| Sooty Mould | 1.0000 | 1.0000 | 1.0000 | 83 |

All 6 test errors are Anthracnose images predicted as Bacterial Canker.

<p>
  <img src="docs/figures/A_group_split_seed42__confusion_matrix_test.png" width="49%" alt="A_group_split_seed42: confusion matrix on 648 test images">
  <img src="docs/figures/A_group_split_seed42__training_curves.png" width="49%" alt="A_group_split_seed42: training curves with selected epoch">
</p>

**Not verified here (reported by the Colab run only):** training histories and times, the inference latency and throughput (T4 GPU: about 5.5 ms per image, 548 images/s; CPU: about 38 ms per image), the Grad-CAM figures.

## 2. Research experiments (separate from the deployment model)

Six models were trained with the same recipe on different splits and seeds in `notebooks/Mango_Leaf_Disease_Training.ipynb` (Colab, Tesla T4). **They are different experiments; their metrics must not be merged or presented as one model's performance.** Test accuracy was independently re-computed for every saved model: the numbers below match (see `docs/experiments/colab_bundle/independent_verification.json`).

| Experiment ID | Train/val/test images | Validation acc | **Test acc** (95% CI) | Test macro-F1 | Test weighted-F1 | Test images with near-identical training thumbnail | Selected/run epochs |
|---|---|---|---|---|---|---|---|
| A_group_split_seed1 | 2743/621/615 | 97.58% | **100.00%** (99.4-100.0) | 1.0000 | 1.0000 | 0.0% | 36/40 |
| A_group_split_seed2 | 2730/623/626 | 99.20% | **99.68%** (98.8-99.9) | 0.9966 | 0.9968 | 0.0% | 28/34 |
| A_group_split_seed42 | 2724/607/648 | 100.00% | **99.07%** (98.0-99.6) | 0.9907 | 0.9907 | 0.0% | 40/40 |
| B_random_split_seed1 | 2785/597/597 | 100.00% | **99.83%** (99.1-100.0) | 0.9983 | 0.9983 | 10.2% | 37/40 |
| B_random_split_seed2 | 2785/597/597 | 100.00% | **100.00%** (99.4-100.0) | 1.0000 | 1.0000 | 9.7% | 39/40 |
| B_random_split_seed42 | 2785/597/597 | 100.00% | **100.00%** (99.4-100.0) | 1.0000 | 1.0000 | 11.2% | 38/40 |

* Group-aware split (A, n = 3 seeds): test accuracy 99.58% (sd 0.47), macro-F1 0.9958 (sd 0.0047).
* Random image-level split (B, n = 3 seeds): test accuracy 99.94% (sd 0.10), macro-F1 0.9994 (sd 0.0010); about 10% of its test images have a near-identical training thumbnail, against 0% for the group split.
* The two split types use different test images. Both are close to the ceiling, and the difference between them is small compared with the width of the confidence intervals. **This does not show that leakage is absent or irrelevant**; see the limitations.

<img src="docs/figures/random_vs_group_comparison.png" width="100%" alt="Random vs group-aware split over three seeds">

All figures (per run: training curves, confusion matrices, per-class metrics; for the deployment model also confidence histogram, reliability diagram, Grad-CAM, error examples, latency) are in `docs/figures/`, named `<experiment ID>__<figure>.png`.

## 3. Limitations (read before using any number above)

1. **Groups are a proxy.** The dataset has no leaf identifiers. Photos of one class taken at most 10 seconds apart (from file-name time stamps) were kept together. This is a heuristic for "same leaf or session", **not verified leaf-level grouping**. Leakage is reduced, not proven eliminated: zoomed, rotated or cropped copies of a leaf taken at other times, and different photos of the same leaf, can still sit on both sides. The dataset authors report only about 1,800 distinct leaves among the 4,000 images.
2. **Class and capture session are confounded.** Four of the eight classes were photographed on a single date and the others on two or three (`docs/figures/class_vs_capture_date.png`). A random forest using only colour statistics reaches 95.6% (random split) and 90.1% (group split) test accuracy; using only the outer border frame, 88.8% and 76.4%; using only image width and height, 33.0% and 36.6% (chance: 12.5%). Colour carries real disease information, so this does not prove that the CNN uses shortcuts, but the data contain cues that are not the disease, and no split of this dataset can remove them. High scores here may partly reflect them.
3. **No external validation.** No second dataset or independently collected field images were evaluated. Expect lower accuracy on new orchards and cameras; measuring it is the most important next experiment.
4. **Near-perfect scores** on a small, single-source dataset (a few hundred test images, a handful of errors) leave wide uncertainty, and they say little about real-world performance. In the leakage audit of the deployment model (`results/leakage_audit.json`), all 6 test errors fall in the third of test images that look least like the training images (embedding similarity): accuracy by similarity third was least similar third: 97.2% (n=216), middle third: 100.0% (n=216), most similar third: 100.0% (n=216). This hints that accuracy drops for less familiar images, but the numbers are small.
5. **Confidence.** Raw scores are *under*-confident (label smoothing); the fitted calibration temperature reached the search bound (0.2) in four of six runs, so no calibration is applied in the app. The 0.50 rule that reports "Other" is a heuristic fixed in advance, not tuned on test data. On the test set of the deployment model, all 6 errors and 7 correct predictions scored below 0.50 (an observation, not a guarantee). In an informal check of five web images, four that are not clear examples of the eight classes (a dog, an aeroplane, a stock photo of a different leaf disease, a spotted leaf) scored 0.34-0.46 and were reported as "Other", and a healthy-leaf photo scored 0.94. This is not an out-of-distribution evaluation.
6. **Closed set of 8 classes**, single label per image.
7. **Treatment text** in the app is general information that has not been reviewed by an agronomist.
8. **Licences.** The code is MIT; the dataset is CC BY-NC 3.0 (non-commercial) on its Mendeley record, and the terms for redistributing or commercially using the trained weights are unconfirmed. See Section 11 and `docs/THIRD_PARTY_NOTICES.md`.

## 4. Features

Image upload, preprocessing, classification, top-1 result with confidence and general guidance; "Other" for low-confidence inputs; accounts with password reset by email; per-user scan history with CSV export; admin panel (users, scans, support tickets, newsletter, statistics, database backup); keyword help chatbot (rule-based, not a language model). Security measures and what is still missing are listed in `docs/SECURITY_AND_LICENSING_CHECKLIST.md`; the app is **not** claimed to be production-ready.

```
Browser --> Flask (app.py) --> inference.py --> MobileNetV2 classifier (model/mango_model_v3.keras)
                |
                +--> SQLite (users, scan history), static/uploads
```

## 5. Dataset

MangoLeafBD: 4,000 images (about 240x320), 8 classes of 500 images, photographed with phones in four orchards in Bangladesh. 21 exact duplicate files were removed before splitting (3,979 images). Reference: Ahmed, S. I., Ibrahim, M., Nadim, M., Rahman, M. M., Shejunti, M. M., Jabid, T., Ali, M. S. (2023). *MangoLeafBD: A comprehensive image dataset to classify diseased and healthy mango leaves.* Data in Brief 47, 108941, doi:10.1016/j.dib.2023.108941. Data: Mendeley Data, doi:10.17632/hxsnvwty3r.1. The project used the Kaggle copy `aryashah2k/mango-leaf-disease-dataset`. The dataset is **not** included in this repository.

## 6. Quick start

Python 3.11 or 3.12 is recommended (3.10 also works, but the latest Pillow, which contains further security fixes, needs 3.11+). The model was saved with Keras 3 (TensorFlow 2.16 or newer).

**Linux / macOS**
```bash
git clone https://github.com/rizz01107/Mango-Leaf-Disease-Detection.git
cd Mango-Leaf-Disease-Detection
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt     # optional: add  -c constraints-tested.txt  for the exact versions that were tested
cp .env.example .env      # then edit .env: SECRET_KEY, ADMIN_PASSWORD, mail settings
python app.py
```

**Windows (PowerShell)**
```powershell
git clone https://github.com/rizz01107/Mango-Leaf-Disease-Detection.git
cd Mango-Leaf-Disease-Detection
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env     # then edit .env
python app.py
```

VS Code users: step-by-step instructions and a checklist are in `docs/RUN_IN_VSCODE.md` (a `.vscode/` folder with a run and test configuration is included).

Open http://127.0.0.1:5000. The admin account is created on first start with `ADMIN_EMAIL` / `ADMIN_PASSWORD` from `.env` (if the password is empty, a random one is printed in the terminal). All settings are listed in `.env.example`; real values must never be committed. **For any deployment beyond your own computer set `PUBLIC_BASE_URL`** (password-reset links are built from it; without it they use the request's Host header, which an attacker can fake) and, optionally, `TRUSTED_HOSTS`. `MAIL_SEND_ASYNC=1` (default) sends reset e-mails in the background. The built-in server is for local use only.

## 7. Reproduce the results

* **Training and experiments:** open `notebooks/Mango_Leaf_Disease_Training.ipynb` in Google Colab (T4 GPU), upload `mango_dataset.zip` into `/content` and run all cells (about 40 minutes for 3 seeds with both split types; set `extra_seeds` to `[]` for about 15 minutes). GPU non-determinism means a re-run will differ slightly from the numbers above.
* **Evaluate the shipped model** (needs the dataset folder with one sub-folder per class):
```bash
pip install -r requirements-dev.txt
python scripts/evaluate_model.py --data-dir path/to/MangoLeafBD --manifest results/split_manifest_seed42.csv --split-column group_split --out-dir results
python scripts/leakage_audit.py  --data-dir path/to/MangoLeafBD --manifest results/split_manifest_seed42.csv --split-column group_split
```
* **Dataset checks:** `notebooks/MangoLeafScan_Dataset_Shortcut_Check.ipynb` (capture dates, image sizes, colour/size probe) and `notebooks/MangoLeafScan_Cross_Dataset_Check.ipynb` (is a second dataset a copy of this one?).

## 8. Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```
`docs/TEST_REPORT.md` lists what was run and what was not.

## 9. Repository structure

```
app.py, inference.py        Flask application; model loading and prediction (no Flask code)
model/                      mango_model_v3.keras (deployment model), class_names.json
notebooks/                  training and evaluation notebook, dataset checks, legacy/ (first random-split notebook)
scripts/                    evaluate_model.py, leakage_audit.py, common.py
results/                    metrics, predictions and plots of the deployment model (re-computed)
docs/                       MODEL_CARD, RESULTS, Technical_Specs, FINAL_AUDIT_REPORT, SECURITY_AUDIT_REPORT, ASSET_AND_LICENSING_REPORT, CHANGELOG_FINAL, TEST_REPORT, release guides, figures/, experiments/
constraints-tested.txt      exact package versions used in the final audit (optional constraints file)
LICENSE                     MIT licence (original code only)
tests/                      pytest suite
templates/, static/         pages and images
.vscode/                    VS Code run and test configuration
.env.example                placeholder settings (no secrets)
```

## 10. Screenshots

![Home](https://github.com/user-attachments/assets/7f124d37-df78-458c-a028-ab7e5eea43d4)
<img width="100%" alt="Login and sign up" src="https://github.com/user-attachments/assets/822d42ea-818c-48d0-903d-934a9be8107e" />
<img width="100%" alt="Prediction result" src="https://github.com/user-attachments/assets/5b9e6045-83f9-440d-929d-e30a15ec9d54" />
<img width="100%" alt="Admin panel" src="https://github.com/user-attachments/assets/30e2cf2f-504b-4c94-b6ae-b73dae6b1fd8" />

These screenshots come from the first version of the interface and were not re-taken. Their availability could not be verified when this release was prepared, and the rights of the images they show are documented in `docs/ASSET_REVIEW.md`.

## 11. Licence, third-party materials, citation, contact

**Licence.** The original code of this project is released under the **MIT licence** (`LICENSE`, copyright 2026 Muhammad Rizwan). The MIT licence applies only to that original code. It does **not** automatically apply to third-party datasets, images, pre-trained weights, libraries or other third-party materials, which keep their own terms (`docs/THIRD_PARTY_NOTICES.md`):

* **MangoLeafBD dataset:** CC BY-NC 3.0 (attribution, non-commercial), as documented on its Mendeley record. It is not included here. The licence of the Kaggle copy was not verified.
* **Trained weights (`model/mango_model_v3.keras`) and ImageNet pre-trained weights:** redistribution and commercial-use terms have **not been legally confirmed**. Do not assume that commercial use of the trained model is permitted; treat it as research and non-commercial until confirmed.
* **Images:** the rights of several images in `static/images/` and of the README screenshots are not documented; see `docs/ASSET_REVIEW.md`. They are not licensed under MIT by this repository.

**Citation.** Please cite this repository (`CITATION.cff`) and the dataset paper listed in Section 5.

**Contact.** Muhammad Rizwan: [rizwan01107@gmail.com](mailto:rizwan01107@gmail.com), +92 3137033662, [GitHub](https://github.com/rizz01107), [LinkedIn](https://www.linkedin.com/in/rizz01107). Contributions: see `CONTRIBUTING.md`.
