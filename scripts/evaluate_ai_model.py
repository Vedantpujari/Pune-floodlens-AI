"""Evaluate the FloodLens AI image classification pipeline against a labelled dataset.

Expected folder layout:
  <dataset_dir>/
    NO_VISIBLE_WATERLOGGING/*.jpg|png|webp
    MINOR_VISIBLE_WATERLOGGING/*.jpg|png|webp
    SIGNIFICANT_VISIBLE_WATERLOGGING/*.jpg|png|webp
    SEVERE_VISIBLE_WATERLOGGING/*.jpg|png|webp
    UNCERTAIN_OR_UNUSABLE/*.jpg|png|webp

Computes accuracy, macro F1, per-class precision/recall, and confusion matrix,
writing results to data/ai/eval_metrics.json for `/api/v1/ai/model-info`.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.services.ai_classifier import (  # noqa: E402
    WATERLOGGING_CATEGORIES,
    classify_waterlogging_image,
)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def evaluate_directory(dataset_dir: Path, output_path: Path) -> dict:
    y_true: list[str] = []
    y_pred: list[str] = []
    model_version = "unknown"

    for category in WATERLOGGING_CATEGORIES:
        cat_dir = dataset_dir / category
        if not cat_dir.exists():
            continue
        for img_path in sorted(cat_dir.iterdir()):
            if img_path.suffix.lower() not in IMAGE_EXTS:
                continue
            out = classify_waterlogging_image(img_path.read_bytes())
            model_version = out.model_version
            y_true.append(category)
            y_pred.append(out.predicted_category)

    if not y_true:
        raise RuntimeError(f"No labelled images found under {dataset_dir}")

    acc = float(accuracy_score(y_true, y_pred))
    macro_f1 = float(f1_score(y_true, y_pred, labels=WATERLOGGING_CATEGORIES, average="macro", zero_division=0))
    cm = confusion_matrix(y_true, y_pred, labels=WATERLOGGING_CATEGORIES).tolist()
    report = classification_report(
        y_true,
        y_pred,
        labels=WATERLOGGING_CATEGORIES,
        output_dict=True,
        zero_division=0,
    )

    payload = {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_dir": str(dataset_dir),
        "sample_count": len(y_true),
        "model_version": model_version,
        "accuracy": round(acc, 4),
        "macro_f1": round(macro_f1, 4),
        "labels": WATERLOGGING_CATEGORIES,
        "confusion_matrix": cm,
        "classification_report": report,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate FloodLens AI image classifier.")
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "data" / "ai" / "labelled",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "data" / "ai" / "eval_metrics.json",
    )
    args = parser.parse_args()
    result = evaluate_directory(args.dataset_dir, args.output)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
