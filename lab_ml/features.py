"""Image feature extractors shared by training and serving.

HSV histogram is deliberately simple: it is the classical Ch3 baseline and it
also exposes the colour/background shortcut that the lab is designed to study.
HOG is used only in the offline experiments (training / evaluation), not in the
first demo model service.
"""

from __future__ import annotations

import base64
import re
from typing import Optional

import cv2
import numpy as np

HSV_SIZE = 128
HOG_SIZE = 128
_EPS = 1e-8


def resize_bgr(img: np.ndarray, size: int = HSV_SIZE) -> np.ndarray:
    """Resize to a square, preserving aspect ratio distortions (baseline only)."""
    return cv2.resize(img, (size, size), interpolation=cv2.INTER_AREA)


def hsv_features(img_bgr: np.ndarray, size: int = HSV_SIZE) -> np.ndarray:
    """8x8x8 HSV histogram (L1-normalised) + 9 colour moments = 521 dims.

    The histogram is computed on the whole image, exactly like the classical
    baseline in the course.  This is intentional: it counts background pixels
    too, which is what makes the background-bias analysis meaningful.
    """
    if img_bgr is None:
        raise ValueError("empty image")
    img = resize_bgr(img_bgr, size)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist(
        [hsv], [0, 1, 2], None, [8, 8, 8], [0, 180, 0, 256, 0, 256]
    ).astype(np.float32).ravel()
    total = float(hist.sum())
    if total > 0:
        hist /= total

    moments = []
    for ch in cv2.split(img.astype(np.float32)):
        mean = float(ch.mean())
        std = float(ch.std())
        skew = float(np.mean((ch - mean) ** 3))
        moments.extend([mean, std, skew])
    return np.concatenate([hist, np.asarray(moments, dtype=np.float32)])


def hog_features(img_bgr: np.ndarray, size: int = HOG_SIZE, cells: int = 16, bins: int = 9) -> np.ndarray:
    """HOG: 16x16 cells of 8x8 px, 2x2 blocks, stride 1 cell, 9 unsigned bins.

    128x128 -> 15x15 blocks x 4 cells x 9 bins = 8100 values.
    Implemented explicitly so the report can show the exact computation and
    because OpenCV 5 removed cv2.HOGDescriptor.
    """
    if img_bgr is None:
        raise ValueError("empty image")
    img = resize_bgr(img_bgr, size)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.sqrt(gx * gx + gy * gy)
    ang = np.mod(np.arctan2(gy, gx), np.pi)  # unsigned 0..pi
    cell_px = size // cells
    hist = np.zeros((cells, cells, bins), dtype=np.float32)
    bin_idx = np.minimum((ang / np.pi * bins).astype(np.int32), bins - 1)
    for cy in range(cells):
        for cx in range(cells):
            y0, y1 = cy * cell_px, (cy + 1) * cell_px
            x0, x1 = cx * cell_px, (cx + 1) * cell_px
            np.add.at(hist[cy, cx], bin_idx[y0:y1, x0:x1].ravel(), mag[y0:y1, x0:x1].ravel())

    blocks = []
    for by in range(cells - 1):
        for bx in range(cells - 1):
            v = hist[by:by + 2, bx:bx + 2].ravel()
            v = v / (np.linalg.norm(v) + _EPS)
            v = np.minimum(v, 0.2)
            v = v / (np.linalg.norm(v) + _EPS)
            blocks.append(v)
    return np.concatenate(blocks).astype(np.float32)


_DATA_URL_RE = re.compile(r"^data:image/[a-zA-Z0-9.+-]+;base64,(.+)$", re.S)


def decode_data_url(data_url: str) -> Optional[np.ndarray]:
    """Decode a data:image/...;base64,... URL or a raw base64 string to BGR."""
    if not data_url:
        return None
    payload = data_url
    m = _DATA_URL_RE.match(data_url.strip())
    if m:
        payload = m.group(1)
    try:
        raw = base64.b64decode(payload, validate=False)
    except Exception:
        return None
    if not raw:
        return None
    arr = np.frombuffer(raw, dtype=np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)


def encode_data_url(img_bgr: np.ndarray, ext: str = ".jpg") -> str:
    ok, buf = cv2.imencode(ext, img_bgr)
    if not ok:
        raise ValueError("could not encode image")
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")
