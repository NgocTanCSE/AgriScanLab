"""AgriScan Lab — model service.

Loads the classical baseline(s) produced by research/scripts/train_classical.py
and exposes a small JSON API for the PHP backend and the Lab Web Console.

Contract matches api/services/ai.php::normalizePrediction():
    crop, crop_label, disease, disease_label, pathogen, severity,
    confidence, recommendation, regions, topk

Run locally:
    MODEL_DIR=research/outputs/models uvicorn app:app --port 8000
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from lab_ml.features import decode_data_url, hsv_features, hog_features
from lab_ml.labels import CLASSES, DISPLAY_LABELS, RECOMMENDATIONS, SCIENTIFIC_NAMES

MODEL_DIR = Path(os.getenv("MODEL_DIR", "/models"))
CROP_LABELS = {"rice": "Lúa", "durian": "Sầu riêng", "tomato": "Cà chua", "maize": "Ngô"}

app = FastAPI(title="AgriScan Lab model service", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_cache: dict[str, dict[str, Any]] = {}


class PredictIn(BaseModel):
    image: str = Field(..., description="data:image/...;base64,... or raw base64")
    crop: Optional[str] = None
    model: Optional[str] = None


def _read_meta(model_dir: Path) -> Optional[dict[str, Any]]:
    meta_path = model_dir / "meta.json"
    model_path = model_dir / "model.joblib"
    if not meta_path.is_file() or not model_path.is_file():
        return None
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception:
        return None
    meta["_dir"] = str(model_dir)
    meta["_model_path"] = str(model_path)
    return meta


def discover_models() -> list[dict[str, Any]]:
    models: list[dict[str, Any]] = []
    if not MODEL_DIR.is_dir():
        return models
    for child in sorted(MODEL_DIR.iterdir()):
        if not child.is_dir():
            continue
        meta = _read_meta(child)
        if meta:
            models.append(meta)
    return models


def load_model(name: Optional[str]) -> dict[str, Any]:
    models = discover_models()
    if not models:
        raise HTTPException(status_code=503, detail="Chưa có model trong MODEL_DIR.")
    if name:
        found = next((m for m in models if m.get("name") == name), None)
        if not found:
            raise HTTPException(status_code=404, detail=f"Không tìm thấy model {name}.")
        meta = found
    else:
        meta = models[0]
    key = meta["_model_path"]
    if key not in _cache:
        _cache[key] = {
            "meta": meta,
            "model": joblib.load(key),
        }
    return _cache[key]


def _topk(probs: np.ndarray, classes: list[str], k: int = 4) -> list[dict[str, Any]]:
    order = np.argsort(probs)[::-1][:k]
    out = []
    for i in order:
        slug = classes[int(i)]
        out.append({
            "label": slug,
            "display_label": DISPLAY_LABELS.get(slug, slug),
            "score": round(float(probs[int(i)]) * 100.0, 1),
        })
    return out


@app.get("/health")
def health():
    models = discover_models()
    return {
        "status": "ok" if models else "degraded",
        "model_dir": str(MODEL_DIR),
        "models": [m.get("name") for m in models],
        "count": len(models),
    }


@app.get("/models")
def models():
    out = []
    for m in discover_models():
        out.append({
            "name": m.get("name"),
            "version": m.get("version"),
            "kind": m.get("kind"),
            "crop": m.get("crop"),
            "classes": m.get("classes", []),
            "metrics": m.get("metrics", {}),
            "trained_at": m.get("trained_at"),
        })
    return {"models": out}


@app.post("/predict")
def predict(body: PredictIn):
    started = time.time()
    img = decode_data_url(body.image)
    if img is None:
        raise HTTPException(status_code=400, detail="Ảnh không hợp lệ hoặc không giải mã được.")

    loaded = load_model(body.model)
    meta = loaded["meta"]
    model = loaded["model"]
    kind = meta.get("kind", "hsv_svm")

    if kind == "hog_svm":
        feat = hog_features(img)
    else:
        feat = hsv_features(img)
    feat = np.asarray(feat, dtype=np.float32).reshape(1, -1)

    classes = meta.get("classes") or CLASSES
    if hasattr(model, "predict_proba"):
        probs = np.asarray(model.predict_proba(feat)[0], dtype=np.float64)
    elif hasattr(model, "decision_function"):
        scores = np.asarray(model.decision_function(feat), dtype=np.float64).ravel()
        scores = scores - scores.max()
        probs = np.exp(scores) / np.exp(scores).sum()
    else:
        pred = int(model.predict(feat)[0])
        probs = np.zeros(len(classes), dtype=np.float64)
        probs[pred] = 1.0

    best = int(np.argmax(probs))
    slug = classes[best]
    topk = _topk(probs, classes, k=min(4, len(classes)))
    confidence = round(float(probs[best]) * 100.0, 1)

    return {
        "crop": meta.get("crop", body.crop or "rice"),
        "crop_label": CROP_LABELS.get(meta.get("crop", "rice"), "Lúa"),
        "disease": slug,
        "disease_label": meta.get("display_labels", {}).get(slug, DISPLAY_LABELS.get(slug, slug)),
        "pathogen": meta.get("scientific_names", {}).get(slug, SCIENTIFIC_NAMES.get(slug, "")),
        "severity": meta.get("severity", {}).get(slug, "warning"),
        "confidence": confidence,
        "recommendation": meta.get("recommendations", {}).get(slug, RECOMMENDATIONS.get(slug, "")),
        "regions": [],
        "topk": topk,
        "model_name": meta.get("name"),
        "model_version": meta.get("version"),
        "latency_ms": int((time.time() - started) * 1000),
    }
