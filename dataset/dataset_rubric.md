# M-Sand Dataset Collection & Labeling Rubric

## 1. Purpose
Good / Medium / Poor labels must follow **documented, defensible criteria** — never blind labels on random internet images.

## 2. Photo Capture Protocol (Keep Consistent)
- **Camera Distance:** Fixed height (~25-30 cm) straight top-down view (avoid tilted angles).
- **Lighting:** Diffused daylight or consistent white LED light (avoid harsh shadows or flash glare).
- **Background / Tray:** Flat matte dark tray for strong contrast with crushed stone sand grains.
- **Sample Spread:** Thin, even single-to-shallow layer so individual grains are visible.
- **Optional Calibration:** Place a reference ruler beside the tray if physical `pixels_per_mm` conversion is desired.
- **Batch ID:** Assign a unique `batch_id` to each physical sand pile. Multiple photos from the same pile share the **same `batch_id`** so group splitting prevents data leakage.

## 3. Visual Quality Labeling Rubric

| Class | Visual Criteria (Assistive Annotation) | Supporting Lab Criteria (When Available) |
|---|---|---|
| **Good** | Clean, well-graded mix of angular/cubical grains; minimal visible stone-dust/clay coating; no clumping; free from visible foreign matter. | Sieve gradation meets target IS 383:2016 zone (e.g., Zone II); fines <75 um within applicable limit. |
| **Medium** | Moderate visible fine dust coating OR mildly uneven visual gradation / slightly flaky particles; warrants lab verification. | Borderline gradation or fines near upper limit, or minor deviations needing mix-design adjustment. |
| **Poor** | Heavy stone-dust/silt/clay clumping; excessive flaky/elongated or overly powdery/coarse look; visible organic/foreign impurities. | Fails sieve grading zone OR exceeds fines <75 um limit OR fails deleterious material checks. |

## 4. Required `dataset/metadata/manifest.csv` Columns

```csv
filename,batch_id,label,source_type,source_ref,lab_verified,notes
sample_001.jpg,BATCH_A01,Good,custom_capture,College Lab Batch A,true,Zone II verified via sieve test
sample_002.jpg,BATCH_A01,Good,custom_capture,College Lab Batch A,true,Second angle same batch
sample_003.jpg,BATCH_B01,Poor,custom_capture,Quarry Sample B,false,Visible clay clumping; expert visual label
```

## 5. Quality Checks Before Training
1. Remove corrupted / unreadable files.
2. Remove exact duplicates (SHA-256) and near-duplicates (perceptual hash).
3. Verify minimum resolution (`>= 224 x 224`).
4. Group-split by `batch_id` into `train` (70%), `val` (15%), `test` (15%).
5. Apply data augmentation **only on `train`**.
