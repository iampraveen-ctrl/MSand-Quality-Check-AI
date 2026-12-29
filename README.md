# MSand Quality Check AI

An engineering-grade **Manufactured Sand (M-Sand) Visual Quality Assessment & Laboratory-Assisted IS 383:2016 Review** system built as a B.E. Computer Science Final Year Project.

> **Important Disclaimer:** Visual AI analysis provides an assistive estimate based solely on image characteristics and **cannot** certify M-Sand quality or replace standardized laboratory testing. Grain measurements from uncalibrated photographs are reported in **pixels (`px` / `px^2`)** only. Official IS 383:2016 compliance requires accredited laboratory test reports verified against the current BIS document.

---

## Core Architecture

1. **Hybrid AI & CV Pipeline (Developer 1)**
   - Image Validation & Quality Check (format, size, resolution, blur, brightness)
   - OpenCV Analysis (grain segmentation, contours, pixel-size stats, texture/GLCM, edges, color histogram, visual dust/fines indicator)
   - MobileNetV2 CNN Feature Extraction + PCA/Scaler Fusion + Random Forest Classifier (`Good` / `Medium` / `Poor`)
2. **Laboratory, Compliance, Database & UI (Developer 2)**
   - Sieve Analysis, Fineness Modulus, Silt/Fines, Water Absorption, Specific Gravity, Moisture Content
   - Configurable `config/is383_rules.json` (documented edition, aggregate type, grading zone, clause citations)
   - SQLite + SQLAlchemy ORM persistence & searchable history
   - ReportLab PDF & CSV exports in `reports/generated/`
   - Clean light-themed Streamlit Dashboard with Plotly charts

---

## Quick Start

### Option A: VS Code Terminal (PowerShell)
```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
pytest tests/test_phase0_setup.py -v
```

### Option B: Git Bash
```bash
source .venv/Scripts/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
pytest tests/test_phase0_setup.py -v
```

---

## Two-Developer GitHub Workflow

- **Branches:** `main` (stable) <- `dev` (integration) <- `feat/dev1-*` / `feat/dev2-*`
- **Developer 1 owns:** `src/cv/`, `src/ml/`, `tests/test_cv_pipeline.py`, `dataset/dataset_rubric.md`, `notebooks/`
- **Developer 2 owns:** `ui/`, `assets/`, `app.py`, `src/lab/`, `src/db/`, `src/reports/`, `config/is383_rules.json`
- **Shared contracts (edit via PR only):** `src/schemas/contracts.py`, `config/settings.py`, `src/services/analysis_service.py`, `requirements.txt`

---

## Project Status

- [x] Architecture & Roadmap Approved
- [x] **Phase 0:** Project structure, config, logging, shared contracts, `.gitignore`, `requirements.txt`
- [ ] Phase 1: OpenCV Computer Vision Pipeline
- [ ] Phase 2: Laboratory & IS 383:2016 Rule Engine
- [ ] Phase 3: SQLite Database Layer
- [ ] Phase 4: Dataset Pipeline & Hybrid CNN + Random Forest Training
- [ ] Phase 5: PDF/CSV Reports & Orchestration Service
- [ ] Phase 6: Streamlit UI (All 14 Modules)
- [ ] Phase 7: Full Testing & Hardening
- [ ] Phase 8: Deployment & Final Year Documentation
