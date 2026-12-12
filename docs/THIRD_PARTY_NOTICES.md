# Third-party materials and their terms

The MIT licence in `LICENSE` covers the original code of this repository. It does **not** automatically apply to the materials below, and it does not imply that commercial use of the trained model is permitted.

| Material | Terms | Status |
|---|---|---|
| **MangoLeafBD dataset** (Ahmed et al., 2023, Data in Brief 47, 108941; Mendeley Data doi:10.17632/hxsnvwty3r.1) | **CC BY-NC 3.0**: attribution required, non-commercial use only (stated on the Mendeley record). The dataset is **not** included in this repository | The licence of the Kaggle copy `aryashah2k/mango-leaf-disease-dataset` was **not verified** |
| **Trained model weights** (`model/mango_model_v3.keras`) | Trained on the non-commercial dataset above, starting from ImageNet-pre-trained MobileNetV2 weights | Whether redistribution of the weights, or their commercial use, is allowed has **not been legally confirmed**. Treat the weights as research and non-commercial until confirmed |
| **ImageNet pre-trained MobileNetV2 weights** (loaded through Keras) | Terms of the weights and of the ImageNet data were **not checked** | unconfirmed |
| **Images in `static/images/`, README screenshots** | see `docs/ASSET_REVIEW.md` | several are unconfirmed |
| **Python libraries** (Flask and extensions, TensorFlow/Keras, NumPy, Pillow, scikit-learn, matplotlib, pytest, ...) | each under its own licence, installed from PyPI | not audited here |
| **Front-end libraries loaded from public CDNs** (Bootstrap, Bootstrap Icons, jQuery, phone-number input script, Chart.js, html2canvas, html2pdf) | each under its own licence; they are not copied into this repository; loaded without Subresource Integrity hashes | not audited here |
| **Google Translate widget** (`translate.google.com`, language switch in the page header) | Google's terms; the visitor's browser contacts Google on every page | not audited here |

If you reuse or redistribute this work, keep the dataset attribution and respect the non-commercial condition of the dataset.
