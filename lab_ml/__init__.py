"""Shared ML helpers for AgriScan Lab.

Keep this package dependency-light: numpy + OpenCV only.  It is imported by
both the offline training scripts (research/) and the FastAPI model service.
"""

from .labels import CLASSES, DISPLAY_LABELS, SCIENTIFIC_NAMES, RECOMMENDATIONS
from .features import (
    hsv_features,
    hog_features,
    resize_bgr,
    decode_data_url,
    encode_data_url,
)

__all__ = [
    "CLASSES",
    "DISPLAY_LABELS",
    "SCIENTIFIC_NAMES",
    "RECOMMENDATIONS",
    "hsv_features",
    "hog_features",
    "resize_bgr",
    "decode_data_url",
    "encode_data_url",
]
