# Trained Models Directory

Stores trained hybrid AI pipeline artifacts generated in Phase 4:

- `cnn_extractor.keras` — MobileNetV2 feature extractor backbone
- `feature_pipeline.joblib` — Fitted `StandardScaler` + optional `PCA` transformer
- `rf_classifier.joblib` — Fitted Random Forest visual quality classifier
- `model_metadata.json` — Model version, dataset counts, class labels, hyperparameters, and actual hold-out test evaluation metrics

> Large model binaries (`.keras`, `.h5`, `.joblib`, `.pkl`) are excluded by `.gitignore`.
> Share trained artifacts via **GitHub Releases**, **Git LFS**, or private cloud storage.
