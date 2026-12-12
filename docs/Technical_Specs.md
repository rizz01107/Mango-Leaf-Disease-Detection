# MangoLeafScan AI: technical specifications

| Area | Specification |
|---|---|
| Deployment model | `model/mango_model_v3.keras` = experiment A_group_split_seed42; MD5 `32ed06994159a79bcdb462171c911578` |
| Architecture | MobileNetV2 (ImageNet) + GAP + Dropout 0.3 + Dense(8, softmax); 2,268,232 parameters |
| Input | 224x224x3, raw 0-255 (rescaling to [-1, 1] and augmentation are layers inside the model); images decoded to RGB, bilinear resize |
| Classes (order) | Anthracnose, Bacterial Canker, Cutting Weevil, Die Back, Gall Midge, Healthy, Powdery Mildew, Sooty Mould |
| Rejection rule | top-1 score < 0.50 is reported as "Other" (heuristic) |
| Data | MangoLeafBD, 4,000 images, 3,979 after removing 21 exact duplicates |
| Split | group-aware 70/15/15 (10-second time-stamp groups per class; proxy), seed 42: 2,724 / 607 / 648 |
| Training | Adam; head 1e-3 (max 15 epochs), last 50 layers 1e-5 (max 25 epochs); label smoothing 0.05; early stopping patience 6; best epoch by validation loss |
| Test result (verified) | accuracy 99.07% (642/648), macro-F1 0.9907, weighted-F1 0.9907 |
| Latency (reported, Colab T4 / 2 vCPU Xeon) | GPU about 5.5 ms per image (forward), CPU about 38 ms; batch throughput GPU 548 images/s, CPU 34.5 images/s |
| Software | Python 3.10-3.12, TensorFlow >= 2.16 (Keras 3), Flask 3, SQLAlchemy, Flask-Login, Flask-WTF, Flask-Limiter, Flask-Mail |
| Upload limits | JPG, PNG, WEBP, BMP, JFIF; 8 MB; at most 50 megapixels |
| Configuration | environment variables / `.env` (see `.env.example`) |
| Licence | code: MIT (`LICENSE`); dataset CC BY-NC 3.0; weights and images: see `docs/THIRD_PARTY_NOTICES.md` and `docs/ASSET_REVIEW.md` |
