# Model card: MangoLeafScan AI classifier (`mango_model_v3.keras`)

## Model details
* **Task:** single-label image classification of one mango leaf photo into 8 classes: Anthracnose, Bacterial Canker, Cutting Weevil, Die Back, Gall Midge, Healthy, Powdery Mildew, Sooty Mould (class order in `model/class_names.json`).
* **Architecture:** MobileNetV2 (ImageNet weights) + global average pooling + dropout 0.3 + dense 8 (softmax). Random flip, rotation, zoom, contrast and brightness (training only) and the rescaling to [-1, 1] are layers inside the model; the input is a raw 0-255 RGB image of 224x224 pixels.
* **Size:** 2,268,232 parameters, 23.3 MB, MD5 `32ed06994159a79bcdb462171c911578`.
* **Developer:** Muhammad Rizwan (final-year project). Experiment ID: **A_group_split_seed42**; trained in `notebooks/Mango_Leaf_Disease_Training.ipynb` on a Colab T4 GPU (TensorFlow 2.21, Keras 3.13.2).
* **Training recipe:** Adam; stage 1 head only (learning rate 1e-3, up to 15 epochs); stage 2 last 50 backbone layers (1e-5, up to 25 epochs; BatchNorm frozen); categorical cross-entropy with label smoothing 0.05; the epoch with the lowest validation loss is kept in each stage; early stopping patience 6; batch size 32; seed 42.

## Intended use
Demonstration and research on leaf-disease recognition; a teaching example of a transfer-learning pipeline and of leakage-aware evaluation. A user photographs a single mango leaf (flat, in focus, well lit) and receives a *suggested* class with the model's confidence and general information.

## Out-of-scope use
Agronomic decisions without expert confirmation; commercial deployment (the training data are non-commercial licensed); photographs of whole trees, fruit, several leaves, or crops other than mango; diseases outside the 8 classes; severity estimation.

## Training and evaluation data
MangoLeafBD (Ahmed et al., 2023, Data in Brief 47, 108941), 4,000 images in 8 balanced classes from four orchards in Bangladesh, phone cameras. After removing 21 exact duplicate files: 3,979 images, split 70/15/15 with photos of one class taken within 10 seconds of each other kept together (groups from file-name time stamps, a proxy for leaf identity): 2,724 train / 607 validation / 648 test images (`results/split_manifest_seed42.csv`). The validation split was used for early stopping and best-epoch selection; the test split only for the numbers below.

## Evaluation (verified by re-computation with `scripts/evaluate_model.py`)
| Split | Images | Accuracy | Macro-F1 | Weighted-F1 |
|---|---|---|---|---|
| Test | 648 | 99.07% (95% CI 98.0-99.6%) | 0.9907 | 0.9907 |

The 6 test errors are all Anthracnose predicted as Bacterial Canker (Anthracnose recall 0.923). Per-class metrics, confusion matrix and predictions: `results/`. Five other models trained with the same recipe on other seeds and on random splits gave similar scores (`docs/RESULTS.md`); they are separate experiments.

## Confidence and calibration
Softmax scores are not calibrated probabilities. Raw scores are *under*-confident (label smoothing): ECE 0.064 on the test set. Temperature scaling fitted on validation data reached the lower search bound (T = 0.2), so the fit is unreliable and **no calibration is applied** in the app. Predictions with a top-1 score below 0.50 are reported as "Other"; the threshold was fixed in advance, not tuned on test data. On the test set all 6 errors and 7 of the correct predictions scored below 0.50 (an observation on 648 images, not a guarantee).

## Limitations and risks
* Single dataset, one country, plain backgrounds, phone cameras: no external or field validation was done.
* Photo groups are a proxy for leaf identity; leakage is reduced, not proven eliminated. Classes are strongly tied to capture date, so session cues (background, lighting, camera) may help the model; a colour-statistics random forest reaches 90% on the same group split (`README.md`, limitation 2).
* No "not a leaf" class. Unrelated images can still receive a class if the score reaches 0.50.
* Only eight classes; a leaf with another disease or several diseases is forced into one of them or reported as "Other".
* The treatment text in the application is general information that has not been reviewed by an agronomist.
* Mistakes between Anthracnose and Bacterial Canker occurred in the test set; a wrong "Healthy" or wrong disease label could lead to delayed or unnecessary action.

## Ethical considerations
The model must support, not replace, an expert. Photos uploaded to the web application are stored on the server and are reachable by their (random) URL; operators must tell users, set a retention policy and comply with local data-protection law before public use.

## Licence and provenance
* The **code** that loads and serves the model is MIT-licensed (`LICENSE`).
* The **weights** are not covered by that statement. They were trained on MangoLeafBD (CC BY-NC 3.0, non-commercial) starting from ImageNet-pre-trained MobileNetV2 weights. Whether the weights may be redistributed, and whether they may be used commercially, has **not been legally confirmed**; do not assume it. Use them for research and non-commercial purposes.
* Details and the other third-party terms: `docs/THIRD_PARTY_NOTICES.md`.
* Contact: Muhammad Rizwan, rizwan01107@gmail.com.

## How to use
```python
from inference import LeafClassifier
clf = LeafClassifier()                 # loads model/mango_model_v3.keras and model/class_names.json
pred = clf.predict_file("leaf.jpg")    # Prediction(label, confidence, top_class, top3)
print(pred.label, pred.confidence)
```
