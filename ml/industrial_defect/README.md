# Industrial Surface Defect Detection (KolektorSDD2)

Refactored from the uploaded `notebook.ipynb` into modular PyTorch training and inference scripts.

> **Important:** This model is trained on the **KolektorSDD2** industrial surface-defect dataset. It is strictly a **research demo for industrial inspection** and must **never** be used for medical diagnosis or human injury analysis.

## Architecture & Methodology Preserved
- **Model:** `UNetPyTorch` (`base=32`, ~7.8M parameters)
- **Input Size:** `144 x 400` (width x height, `INTER_AREA` resize, RGB `[0, 1]`)
- **Loss:** `BCEWithLogitsLoss + DiceLoss`
- **Semi-Supervised Method:** Mean Teacher (Student + EMA Teacher with `alpha=0.99`, weak flip view for teacher, strong photometric + cutout view for student, MSE consistency with 5-epoch ramp-up)
- **Dataset Split:** Stratified 80/20 train/validation split (`VAL_SEED=123`)

## Required Dataset Layout
Extract `KolektorSDD2.zip` so the target directory contains:
- `labeled_experiment/` (`*.png` and `*_GT.png`)
- `unlabeled_experiment/` (`*.png`)
- `test/` (`*.png` and `*_GT.png`)

## Training (Windows PowerShell)
```powershell
cd F:\medinexa-ai.tech
.\backend\.venv\Scripts\pip.exe install -r ml\industrial_defect\requirements.txt
.\backend\.venv\Scripts\python.exe -m ml.industrial_defect.train --data-dir "F:\datasets\KolektorSDD2" --method both --seeds 0 1 2
```

For a quick smoke test:
```powershell
.\backend\.venv\Scripts\python.exe -m ml.industrial_defect.train --data-dir "F:\datasets\KolektorSDD2" --smoke-test
```

Trained checkpoints (`supervised_seed0.pt`, `mt_student_seed0.pt`, `mt_teacher_seed0.pt`) are saved to `ml/industrial_defect/checkpoints/`.
