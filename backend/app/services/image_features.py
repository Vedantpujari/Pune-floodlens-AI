"""Perceptual image hashing (dHash) and color histogram feature extraction."""

from __future__ import annotations

import io
import math

import numpy as np
from PIL import Image


def compute_dhash(image_bytes: bytes, hash_size: int = 8) -> str:
    """Compute a 64-bit difference perceptual hash (dHash) as a 16-char hex string."""
    with Image.open(io.BytesIO(image_bytes)) as img:
        gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
        arr = np.asarray(gray, dtype=np.int16)
    diff = arr[:, 1:] > arr[:, :-1]
    bits = diff.flatten()
    value = 0
    for bit in bits:
        value = (value << 1) | int(bool(bit))
    return f"{value:0{hash_size * hash_size // 4}x}"


def hamming_similarity(hash_a: str | None, hash_b: str | None) -> float | None:
    """Return [0.0, 1.0] perceptual hash similarity from two hex dHashes."""
    if not hash_a or not hash_b or len(hash_a) != len(hash_b):
        return None
    xor_val = int(hash_a, 16) ^ int(hash_b, 16)
    bit_count = len(hash_a) * 4
    distance = xor_val.bit_count()
    return round(max(0.0, 1.0 - (distance / bit_count)), 4)


def compute_color_histogram(image_bytes: bytes, bins_per_channel: int = 16) -> list[float]:
    """Compute L2-normalized 48-bin RGB color histogram for image similarity comparison."""
    with Image.open(io.BytesIO(image_bytes)) as img:
        rgb = img.convert("RGB").resize((128, 128), Image.Resampling.BILINEAR)
        arr = np.asarray(rgb, dtype=np.uint8)

    hist_parts: list[np.ndarray] = []
    for ch in range(3):
        hist, _ = np.histogram(arr[:, :, ch], bins=bins_per_channel, range=(0, 256))
        hist_parts.append(hist.astype(np.float64))

    vec = np.concatenate(hist_parts)
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    return [round(float(x), 6) for x in vec]


def cosine_similarity_vectors(vec_a: list[float] | None, vec_b: list[float] | None) -> float | None:
    """Compute cosine similarity in [0.0, 1.0] between two non-negative feature vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return None
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    na = math.sqrt(sum(a * a for a in vec_a))
    nb = math.sqrt(sum(b * b for b in vec_b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return round(max(0.0, min(1.0, dot / (na * nb))), 4)
