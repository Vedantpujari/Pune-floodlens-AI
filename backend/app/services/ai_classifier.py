"""AI waterlogging image preprocessing, usability gate, and visual classification pipeline.

Supports optional ONNX-exported fine-tuned MobileNetV3/ResNet weights when configured via
AI_MODEL_ONNX_PATH, with an honest, deterministic baseline CV visual analyzer fallback
(`floodlens-cv-baseline-v1.0.0`) until a labelled Wakad dataset is available for fine-tuning.

IMPORTANT: Visual classification estimates surface waterlogging appearance only; it is NEVER
an exact measurement of water depth.
"""

from __future__ import annotations

import io
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps
from scipy.ndimage import laplace

from app.core.config import get_settings

WATERLOGGING_CATEGORIES = [
    "NO_VISIBLE_WATERLOGGING",
    "MINOR_VISIBLE_WATERLOGGING",
    "SIGNIFICANT_VISIBLE_WATERLOGGING",
    "SEVERE_VISIBLE_WATERLOGGING",
    "UNCERTAIN_OR_UNUSABLE",
]

CATEGORY_LABELS = {
    "NO_VISIBLE_WATERLOGGING": "No visible waterlogging",
    "MINOR_VISIBLE_WATERLOGGING": "Minor visible waterlogging",
    "SIGNIFICANT_VISIBLE_WATERLOGGING": "Significant visible waterlogging",
    "SEVERE_VISIBLE_WATERLOGGING": "Severe visible waterlogging",
    "UNCERTAIN_OR_UNUSABLE": "Uncertain or unusable image",
}

DEPTH_DISCLAIMER = (
    "Visual classification estimates surface waterlogging appearance only; "
    "it is never an exact measurement of water depth."
)


@dataclass
class ClassificationOutput:
    model_name: str
    model_version: str
    is_finetuned: bool
    predicted_category: str
    predicted_label: str
    confidence_score: float
    class_probabilities: dict[str, float]
    preprocessing_summary: dict[str, Any]
    disclaimer: str


def _softmax(logits: list[float]) -> list[float]:
    arr = np.asarray(logits, dtype=np.float64)
    arr = arr - np.max(arr)
    exp_arr = np.exp(arr)
    probs = exp_arr / np.sum(exp_arr)
    return [round(float(p), 4) for p in probs]


def preprocess_and_analyze_quality(image_bytes: bytes) -> tuple[np.ndarray, dict[str, Any]]:
    """Decode, orient, resize to 224x224, and compute usability/quality diagnostics."""
    with Image.open(io.BytesIO(image_bytes)) as img:
        img = ImageOps.exif_transpose(img).convert("RGB")
        orig_w, orig_h = img.size
        resized = img.resize((224, 224), Image.Resampling.BILINEAR)

    rgb_arr = np.asarray(resized, dtype=np.float32)  # (224, 224, 3), 0..255
    gray = 0.299 * rgb_arr[:, :, 0] + 0.587 * rgb_arr[:, :, 1] + 0.114 * rgb_arr[:, :, 2]

    lap = laplace(gray)
    sharpness_var = float(np.var(lap))
    mean_brightness = float(np.mean(gray))
    contrast_std = float(np.std(gray))

    usability_issues: list[str] = []
    if min(orig_w, orig_h) < 64:
        usability_issues.append("resolution_too_low")
    if mean_brightness < 22.0:
        usability_issues.append("severely_underexposed")
    if mean_brightness > 242.0:
        usability_issues.append("severely_overexposed")
    if contrast_std < 8.0 or sharpness_var < 12.0:
        usability_issues.append("excessive_blur_or_uniform_frame")

    # Lower half (road surface) visual cues:
    # Standing water reduces high-frequency road texture (lower gradient) and exhibits
    # either low-saturation specular sheen or muddy brownish-gray turbid chromaticity.
    lower = rgb_arr[112:, :, :]
    lower_gray = gray[112:, :]
    lower_lap_var = float(np.var(laplace(lower_gray)))

    r, g, b = lower[:, :, 0], lower[:, :, 1], lower[:, :, 2]
    max_rgb = np.maximum(np.maximum(r, g), b)
    min_rgb = np.minimum(np.minimum(r, g), b)
    saturation = np.where(max_rgb > 1e-5, (max_rgb - min_rgb) / (max_rgb + 1e-5), 0.0)

    # Smooth low-saturation reflective pixels (standing water sheen)
    smooth_sheen_ratio = float(np.mean((saturation < 0.24) & (lower_gray > 65.0) & (lower_gray < 215.0)))
    # Turbid muddy-water pixels (reddish/brownish-gray road runoff)
    turbid_water_ratio = float(np.mean((r >= g) & (g >= b - 8.0) & (saturation >= 0.10) & (saturation <= 0.45) & (lower_gray < 175.0)))
    # Combined lower-frame water coverage proxy [0, 1]
    lower_smoothness = float(max(0.0, min(1.0, 1.0 - math.log1p(lower_lap_var) / 8.0)))

    summary = {
        "original_width": orig_w,
        "original_height": orig_h,
        "resized_dimensions": "224x224",
        "mean_brightness": round(mean_brightness, 2),
        "contrast_std": round(contrast_std, 2),
        "sharpness_laplacian_var": round(sharpness_var, 2),
        "lower_frame_texture_smoothness": round(lower_smoothness, 4),
        "specular_sheen_ratio": round(smooth_sheen_ratio, 4),
        "turbid_chromaticity_ratio": round(turbid_water_ratio, 4),
        "usability_issues": usability_issues,
        "usable": len(usability_issues) == 0,
    }
    return rgb_arr, summary


def _run_onnx_inference(rgb_arr: np.ndarray, onnx_path: Path) -> list[float]:
    import onnxruntime as ort

    # Standard ImageNet NCHW float32 normalization
    x = rgb_arr / 255.0
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    x = (x - mean) / std
    x = np.transpose(x, (2, 0, 1))[None, :, :, :]

    session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    input_name = session.get_inputs()[0].name
    outputs = session.run(None, {input_name: x.astype(np.float32)})
    logits = outputs[0][0].tolist()
    return _softmax(logits[:5])


def _run_baseline_cv_scoring(summary: dict[str, Any]) -> list[float]:
    """Deterministic uncalibrated baseline CV feature scorer (used when no fine-tuned ONNX exists)."""
    if not summary["usable"]:
        return [0.03, 0.03, 0.03, 0.02, 0.89]

    sheen = summary["specular_sheen_ratio"]
    turbid = summary["turbid_chromaticity_ratio"]
    smooth = summary["lower_frame_texture_smoothness"]

    # Composite surface-water index in [0, 1]
    water_index = max(0.0, min(1.0, 0.42 * sheen + 0.35 * turbid + 0.23 * smooth))

    # Map smoothly to logits for the 5 classes
    logits = [
        2.4 - 4.2 * water_index,                # NO_VISIBLE_WATERLOGGING
        1.2 + 2.0 * (1.0 - abs(water_index - 0.35) * 3.0),  # MINOR
        0.8 + 2.6 * (1.0 - abs(water_index - 0.60) * 3.0),  # SIGNIFICANT
        -0.4 + 3.6 * max(0.0, water_index - 0.45),          # SEVERE
        -0.8,                                    # UNCERTAIN_OR_UNUSABLE
    ]
    return _softmax(logits)


def classify_waterlogging_image(image_bytes: bytes) -> ClassificationOutput:
    """Run preprocessing, usability gating, and waterlogging visual classification."""
    settings = get_settings()
    rgb_arr, summary = preprocess_and_analyze_quality(image_bytes)

    onnx_path = Path(settings.ai_model_onnx_path) if settings.ai_model_onnx_path else None
    if onnx_path and onnx_path.exists():
        if not summary["usable"]:
            probs = [0.02, 0.02, 0.02, 0.02, 0.92]
        else:
            probs = _run_onnx_inference(rgb_arr, onnx_path)
        model_name = "MobileNetV3-ONNX (Fine-tuned)"
        model_version = onnx_path.stem
        is_finetuned = True
    else:
        probs = _run_baseline_cv_scoring(summary)
        model_name = "FloodLens Baseline CV Feature Analyzer"
        model_version = "floodlens-cv-baseline-v1.0.0"
        is_finetuned = False

    prob_map = {cat: probs[idx] for idx, cat in enumerate(WATERLOGGING_CATEGORIES)}
    best_idx = int(np.argmax(probs))
    predicted_cat = WATERLOGGING_CATEGORIES[best_idx]
    confidence = float(probs[best_idx])

    return ClassificationOutput(
        model_name=model_name,
        model_version=model_version,
        is_finetuned=is_finetuned,
        predicted_category=predicted_cat,
        predicted_label=CATEGORY_LABELS[predicted_cat],
        confidence_score=round(confidence, 4),
        class_probabilities=prob_map,
        preprocessing_summary=summary,
        disclaimer=DEPTH_DISCLAIMER,
    )


def load_saved_evaluation_metrics() -> dict[str, Any] | None:
    """Load offline evaluation metrics if `data/ai/eval_metrics.json` has been generated."""
    eval_path = Path(__file__).resolve().parents[3] / "data" / "ai" / "eval_metrics.json"
    if not eval_path.exists():
        return None
    try:
        return json.loads(eval_path.read_text(encoding="utf-8"))
    except Exception:
        return None
