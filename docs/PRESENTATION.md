# Presentation texts (every statement is supported by files in this repository)

## GitHub repository description (one line)
Mango leaf disease classifier (MobileNetV2, 8 classes) with a Flask web app, a leakage-aware evaluation on MangoLeafBD (99.07% test accuracy, group-aware split), tests and reproducible notebooks.

Suggested topics: `mango`, `plant-disease`, `computer-vision`, `tensorflow`, `keras`, `mobilenetv2`, `flask`, `image-classification`, `data-leakage`, `reproducible-research`.

## LinkedIn project entry
**MangoLeafScan AI: mango leaf disease detection (final-year project)**
Fine-tuned MobileNetV2 on the public MangoLeafBD dataset (8 classes) and built a Flask web application around it. On a group-aware held-out test set of 648 images the deployed model reaches 99.07% accuracy (macro-F1 0.991). I evaluated group-aware vs random splits over three seeds, re-computed every reported number independently, and documented why the scores are likely an upper-end estimate: the dataset has no leaf identifiers and each class was photographed on only one to three dates, so a colour-statistics random forest already reaches about 90%. I also hardened the web app (CSRF protection, rate limiting, upload validation) and added 75 automated tests. Tech: Python, TensorFlow/Keras, Flask, SQLite, scikit-learn. Code: github.com/rizz01107/Mango-Leaf-Disease-Detection

## Portfolio summary (three sentences)
MangoLeafScan AI classifies mango leaf photos into eight classes with a fine-tuned MobileNetV2 and serves the result through a Flask web application. On a group-aware held-out test set it reaches 99.07% accuracy, and I document that this is for one dataset with session and background cues, not a measure of field performance. The repository includes split manifests, independent re-computation of all numbers, tests and Colab notebooks; the next step is external validation on other orchards.

## Paragraph for emails to supervisors
My final-year project applied transfer learning (MobileNetV2) to mango leaf disease classification on the public MangoLeafBD dataset (eight classes). With a group-aware split (photos taken seconds apart kept together), the model reaches 99.07% test accuracy on 648 images, and 99.58% on average over three seeds (random splits: 99.94%). Because the dataset has no leaf identifiers and each class was photographed on only one to three dates, I treat these figures as upper-end estimates and showed with a simple colour-statistics baseline that non-disease cues exist. I would like to continue with external validation on other orchards, session-aware evaluation and calibration. Code, split manifests and tests: github.com/rizz01107/Mango-Leaf-Disease-Detection

## Do not claim
State-of-the-art accuracy, field validation, production readiness, publication, novelty, or that data leakage was eliminated.

## Contact block (use consistently)
Muhammad Rizwan | rizwan01107@gmail.com | +92 3137033662 | github.com/rizz01107 | linkedin.com/in/rizz01107
