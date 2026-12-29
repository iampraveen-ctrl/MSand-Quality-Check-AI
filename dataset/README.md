# Dataset Directory (Local Only)

Raw datasets, processed splits, and user-uploaded images are **excluded from Git** via `.gitignore`.

## Expected Local Layout

```text
dataset/
├── raw/
│   ├── Good/          # Raw original images labeled Good
│   ├── Medium/        # Raw original images labeled Medium
│   └── Poor/          # Raw original images labeled Poor
├── metadata/
│   └── manifest.csv   # Provenance: filename, batch_id, label, source, lab_verified
├── processed/
│   ├── train/
│   ├── val/
│   └── test/
├── uploads/           # Runtime user uploads stored with UUID filenames
└── dataset_rubric.md  # Defensible labeling criteria & capture protocol
```

See [dataset_rubric.md](dataset_rubric.md) before collecting or labeling images.
