#!/usr/bin/env python3
"""Export the rice-leaf classical models to the Rust inference JSON format.

The Rust service (`rust_lab/`) loads `rust_lab/models/*.json` directly and
re-implements `lab_ml.features` in Rust, so every model file must carry the
scaler + linear coefficients, not a pickled sklearn object.

What this script does
---------------------
1. Reads the four class folders of the public Rice Leaf Disease Images dataset.
2. Extracts HSV (521 dims) and HOG (8100 dims) features from every image.
3. Evaluates each model with the two splits used by the research pipeline:
     grouped 80/20   GroupShuffleSplit(seed=0)  (main, unseen capture groups)
     random  80/20   StratifiedShuffleSplit(seed=0) (leakage comparison)
4. Refits on all data and writes:
     rust_lab/models/hsv_logreg_rice.json
     rust_lab/models/hog_logreg_rice.json
5. Writes small parity fixtures under research/data/parity/:
     parity_images.json       10 images + both feature vectors
     parity_predictions.json  200 images + top-1/top-4 from both models
6. Re-loads the exported JSON and validates shapes / predictions.

Example
-------
    python research/scripts/export_rust_models.py

    # only rebuild the models (skip parity fixtures)
    python research/scripts/export_rust_models.py --no-parity
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime, timezone

import cv2
import numpy as np
from sklearn.linear_model import SGDClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import GroupShuffleSplit, StratifiedShuffleSplit
from sklearn.preprocessing import StandardScaler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from lab_ml.features import HOG_SIZE, HSV_SIZE, hog_features, hsv_features  # noqa: E402
from lab_ml.labels import (  # noqa: E402
    CLASSES,
    DISPLAY_LABELS,
    RECOMMENDATIONS,
    SCIENTIFIC_NAMES,
    SEVERITY_BY_LABEL,
)

FOLDER_TO_CLASS = {
    "Bacterialblight": "bacterial_blight",
    "Blast": "blast",
    "Brownspot": "brown_spot",
    "Tungro": "tungro",
}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
DEFAULT_DATA_DIR = os.path.join(
    REPO_ROOT, ".research_data", "benh_lua", "Rice Leaf Disease Images"
)
DEFAULT_MANIFEST = os.path.join(REPO_ROOT, "research", "data", "manifests", "rice_leaf.csv")
DEFAULT_MODELS_DIR = os.path.join(REPO_ROOT, "rust_lab", "models")
DEFAULT_PARITY_DIR = os.path.join(REPO_ROOT, "research", "data", "parity")

MODEL_SPECS = [
    {
        "name": "hsv_logreg_rice",
        "kind": "hsv_logreg",
        "feature": "hsv",
        "input_size": HSV_SIZE,
        "with_mean": True,
    },
    {
        "name": "hog_logreg_rice",
        "kind": "hog_logreg",
        "feature": "hog",
        "input_size": HOG_SIZE,
        "with_mean": False,
    },
]

SGD_PARAMS = dict(
    loss="log_loss",
    alpha=1e-4,
    max_iter=2000,
    tol=1e-4,
    random_state=42,
)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def r6(value: float) -> float:
    """Round to 6 decimals and normalise negative zero."""
    out = round(float(value), 6)
    return 0.0 if out == 0.0 else out


def r6_list(values) -> list[float]:
    return [r6(v) for v in np.asarray(values, dtype=np.float64).ravel()]


def group_of(filename: str) -> str:
    """Original capture prefix: BLAST1_001.jpg -> BLAST1."""
    base = os.path.splitext(os.path.basename(filename))[0]
    m = re.match(r"^(.*?)[_-]?\d+$", base)
    return m.group(1) if m else base


def rel_posix(path: str) -> str:
    return os.path.relpath(path, REPO_ROOT).replace(os.sep, "/")


def load_manifest(path: str) -> dict[str, dict]:
    if not os.path.isfile(path):
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return {os.path.normpath(r["path"]): r for r in rows}


def discover_dataset(data_dir: str, manifest: dict[str, dict]):
    """Read the four class folders, matching the manifest row order."""
    if not os.path.isdir(data_dir):
        raise SystemExit(f"missing dataset directory: {data_dir}")

    paths: list[str] = []
    rel_paths: list[str] = []
    labels: list[int] = []
    groups: list[str] = []
    skipped: list[str] = []
    manifest_mismatches: list[str] = []

    # sorted() gives Bacterialblight, Blast, Brownspot, Tungro, the same order
    # used by build_manifest.py, so row indices line up with the saved splits.
    for folder in sorted(os.listdir(data_dir)):
        d = os.path.join(data_dir, folder)
        if not os.path.isdir(d):
            continue
        if folder not in FOLDER_TO_CLASS:
            print(f"[warn] ignoring unknown class folder: {folder}", file=sys.stderr)
            continue
        label = FOLDER_TO_CLASS[folder]
        for fn in sorted(os.listdir(d)):
            ext = os.path.splitext(fn)[1].lower()
            if ext not in IMAGE_EXTS:
                continue
            p = os.path.join(d, fn)
            if cv2.imread(p, cv2.IMREAD_COLOR) is None:
                skipped.append(p)
                continue
            rel = rel_posix(p)
            paths.append(p)
            rel_paths.append(rel)
            labels.append(CLASSES.index(label))
            groups.append(group_of(fn))

            row = manifest.get(os.path.normpath(rel))
            if row is not None:
                if row["label"] != label or row["group_id"] != group_of(fn):
                    manifest_mismatches.append(rel)

    if skipped:
        print(f"[warn] skipped {len(skipped)} unreadable images", file=sys.stderr)
    if manifest_mismatches:
        raise SystemExit(
            f"{len(manifest_mismatches)} manifest/folder mismatches, e.g. "
            f"{manifest_mismatches[0]}"
        )
    if manifest:
        missing = set(manifest) - {os.path.normpath(p) for p in rel_paths}
        if missing:
            print(
                f"[warn] {len(missing)} manifest images not found on disk, e.g. "
                f"{sorted(missing)[0]}",
                file=sys.stderr,
            )
    return {
        "paths": paths,
        "rel_paths": rel_paths,
        "y": np.asarray(labels, dtype=np.int64),
        "groups": np.asarray(groups),
        "counts": Counter(CLASSES[i] for i in labels),
    }


def extract_features(paths: list[str]) -> dict[str, np.ndarray]:
    hsv_rows: list[np.ndarray] = []
    hog_rows: list[np.ndarray] = []
    t0 = time.time()
    for i, path in enumerate(paths, 1):
        img = cv2.imread(path, cv2.IMREAD_COLOR)
        if img is None:
            raise SystemExit(f"cannot read image: {path}")
        hsv_rows.append(hsv_features(img))
        hog_rows.append(hog_features(img))
        if i % 500 == 0 or i == len(paths):
            print(f"      {i}/{len(paths)} images  ({time.time() - t0:.1f}s)", flush=True)
    X_hsv = np.vstack(hsv_rows).astype(np.float32)
    X_hog = np.vstack(hog_rows).astype(np.float32)
    return {"hsv": X_hsv, "hog": X_hog}


def make_classifier() -> SGDClassifier:
    return SGDClassifier(**SGD_PARAMS)


def fit_eval(X, y, train_idx, test_idx, with_mean: bool) -> dict:
    scaler = StandardScaler(with_mean=with_mean)
    X_train = scaler.fit_transform(X[train_idx])
    X_test = scaler.transform(X[test_idx])
    clf = make_classifier()
    clf.fit(X_train, y[train_idx])
    pred = clf.predict(X_test)
    return {
        "accuracy": float(accuracy_score(y[test_idx], pred)),
        "macro_f1": float(f1_score(y[test_idx], pred, average="macro")),
        "n_test": int(len(test_idx)),
    }


def fit_final(X, y, with_mean: bool):
    scaler = StandardScaler(with_mean=with_mean)
    X_scaled = scaler.fit_transform(X)
    clf = make_classifier()
    clf.fit(X_scaled, y)
    return scaler, clf


def load_json_model(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def softmax(logits: np.ndarray) -> np.ndarray:
    z = np.asarray(logits, dtype=np.float64)
    z = z - z.max(axis=-1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=-1, keepdims=True)


def predict_from_json(model: dict, features: np.ndarray) -> np.ndarray:
    """Probability matrix from the exported scaler/coef/intercept."""
    X = np.asarray(features, dtype=np.float64)
    mean = model.get("scaler_mean")
    scale = np.asarray(model["scaler_scale"], dtype=np.float64)
    if mean is not None:
        X = (X - np.asarray(mean, dtype=np.float64)) / scale
    else:
        X = X / scale
    coef = np.asarray(model["coef"], dtype=np.float64)
    intercept = np.asarray(model["intercept"], dtype=np.float64)
    return softmax(X @ coef.T + intercept)


def topk_entries(model: dict, probs: np.ndarray, k: int = 4) -> list[dict]:
    order = np.argsort(-probs, kind="stable")[:k]
    return [
        {"label": model["classes"][int(i)], "score": r6(float(probs[int(i)]) * 100.0)}
        for i in order
    ]


# ---------------------------------------------------------------------------
# export
# ---------------------------------------------------------------------------
def export_model(spec: dict, scaler: StandardScaler, clf: SGDClassifier,
                 metrics: dict, trained_at: str) -> dict:
    n_features = len(scaler.scale_)
    if clf.coef_.shape != (len(CLASSES), n_features):
        raise SystemExit(f"{spec['name']}: bad coef shape {clf.coef_.shape}")
    if clf.intercept_.shape != (len(CLASSES),):
        raise SystemExit(f"{spec['name']}: bad intercept shape {clf.intercept_.shape}")

    scale = np.asarray(scaler.scale_, dtype=np.float64)
    if not np.all(np.isfinite(scale)) or np.any(scale == 0):
        raise SystemExit(f"{spec['name']}: invalid scaler scale")
    scale_out = r6_list(scale)
    if not np.all(np.isfinite(scale_out)) or any(v == 0.0 for v in scale_out):
        raise SystemExit(f"{spec['name']}: scaler scale rounds to 0 at 6 decimals")

    payload = {
        "name": spec["name"],
        "version": "0.1.0",
        "kind": spec["kind"],
        "crop": "rice",
        "input_size": spec["input_size"],
        "feature": spec["feature"],
        "classes": list(CLASSES),
        "display_labels": {c: DISPLAY_LABELS[c] for c in CLASSES},
        "scientific_names": {c: SCIENTIFIC_NAMES.get(c, "") for c in CLASSES},
        "recommendations": {c: RECOMMENDATIONS.get(c, "") for c in CLASSES},
        "severity": {c: SEVERITY_BY_LABEL.get(c, "warning") for c in CLASSES},
        "scaler_mean": (
            r6_list(scaler.mean_) if spec["with_mean"] and scaler.mean_ is not None else None
        ),
        "scaler_scale": scale_out,
        "coef": [r6_list(row) for row in clf.coef_],
        "intercept": r6_list(clf.intercept_),
        "metrics": {
            "grouped_80_20": {
                "accuracy": r6(metrics["grouped_80_20"]["accuracy"]),
                "macro_f1": r6(metrics["grouped_80_20"]["macro_f1"]),
                "n_test": int(metrics["grouped_80_20"]["n_test"]),
            },
            "random_80_20": {
                "accuracy": r6(metrics["random_80_20"]["accuracy"]),
                "macro_f1": r6(metrics["random_80_20"]["macro_f1"]),
                "n_test": int(metrics["random_80_20"]["n_test"]),
            },
        },
        "trained_at": trained_at,
    }
    return payload


def write_json(path: str, payload) -> int:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    return os.path.getsize(path)


# ---------------------------------------------------------------------------
# parity fixtures
# ---------------------------------------------------------------------------
def select_parity_indices(y: np.ndarray, n_predictions: int, n_features: int, seed: int):
    """Stratified deterministic selection; feature samples are a subset."""
    if n_predictions % len(CLASSES) != 0:
        raise SystemExit("--n-predictions must be divisible by the number of classes")
    rng = np.random.default_rng(seed)
    per_class = n_predictions // len(CLASSES)
    selected: list[int] = []
    per_class_selected: dict[int, list[int]] = {}
    for ci in range(len(CLASSES)):
        idx = np.flatnonzero(y == ci)
        take = rng.permutation(idx)[:per_class]
        selected.extend(int(i) for i in take)
        per_class_selected[ci] = [int(i) for i in take]

    base, extra = divmod(n_features, len(CLASSES))
    feature_idx: list[int] = []
    for ci in range(len(CLASSES)):
        k = base + (1 if ci < extra else 0)
        feature_idx.extend(per_class_selected[ci][:k])
    if len(feature_idx) != n_features:
        raise SystemExit("internal error selecting feature images")

    return np.asarray(sorted(selected), dtype=np.int64), np.asarray(feature_idx, dtype=np.int64)


def write_parity(parity_dir: str, ds: dict, X: dict[str, np.ndarray],
                 models: dict[str, dict], n_predictions: int,
                 n_features: int, seed: int) -> tuple[int, int]:
    pred_idx, feat_idx = select_parity_indices(ds["y"], n_predictions, n_features, seed)
    rel = ds["rel_paths"]
    y = ds["y"]

    # --- features fixture -------------------------------------------------
    image_rows = []
    for i in feat_idx:
        i = int(i)
        image_rows.append({
            "path": rel[i],
            "label": CLASSES[int(y[i])],
            "hsv_features": r6_list(X["hsv"][i]),
            "hog_features": r6_list(X["hog"][i]),
        })
    images_payload = image_rows
    images_path = os.path.join(parity_dir, "parity_images.json")
    images_size = write_json(images_path, images_payload)

    # --- predictions fixture ---------------------------------------------
    prob_hsv = predict_from_json(models["hsv_logreg_rice"], X["hsv"][pred_idx])
    prob_hog = predict_from_json(models["hog_logreg_rice"], X["hog"][pred_idx])
    prediction_rows = []
    for row_i, i in enumerate(pred_idx):
        i = int(i)
        hsv_k = topk_entries(models["hsv_logreg_rice"], prob_hsv[row_i])
        hog_k = topk_entries(models["hog_logreg_rice"], prob_hog[row_i])
        prediction_rows.append({
            "path": rel[i],
            "label": CLASSES[int(y[i])],
            "hsv_top1": hsv_k[0]["label"],
            "hsv_topk": hsv_k,
            "hog_top1": hog_k[0]["label"],
            "hog_topk": hog_k,
        })
    predictions_payload = prediction_rows
    predictions_path = os.path.join(parity_dir, "parity_predictions.json")
    predictions_size = write_json(predictions_path, predictions_payload)
    return images_size, predictions_size


# ---------------------------------------------------------------------------
# validation
# ---------------------------------------------------------------------------
def validate_model(model: dict, expected_feature: str, expected_n: int) -> None:
    name = model["name"]
    assert model["version"] == "0.1.0", name
    assert model["crop"] == "rice", name
    assert model["input_size"] == 128, name
    assert model["feature"] == expected_feature, name
    assert model["kind"] == ("hsv_logreg" if expected_feature == "hsv" else "hog_logreg"), name
    assert model["classes"] == list(CLASSES), name
    n_classes = len(model["classes"])
    assert len(model["coef"]) == len(model["classes"]), name
    assert len(model["intercept"]) == len(model["classes"]), name
    assert all(len(row) == len(model["scaler_scale"]) for row in model["coef"]), name
    assert len(model["scaler_scale"]) == expected_n, name
    assert len(model["scaler_scale"]) == len(model["coef"][0]), name
    if expected_feature == "hsv":
        assert model["scaler_mean"] is not None, name
        assert len(model["scaler_mean"]) == len(model["scaler_scale"]), name
    else:
        assert model["scaler_mean"] is None, name
    for key in ("display_labels", "scientific_names", "recommendations", "severity"):
        assert set(model[key]) == set(CLASSES), (name, key)
    for metric in ("grouped_80_20", "random_80_20"):
        assert set(model["metrics"][metric]) == {"accuracy", "macro_f1", "n_test"}, name
    flat = np.asarray(model["coef"], dtype=np.float64)
    assert np.all(np.isfinite(flat)), name
    assert np.all(np.isfinite(np.asarray(model["intercept"], dtype=np.float64))), name
    scale = np.asarray(model["scaler_scale"], dtype=np.float64)
    assert np.all(np.isfinite(scale)), name
    assert np.all(scale != 0.0), name
    if model["scaler_mean"] is not None:
        assert np.all(np.isfinite(np.asarray(model["scaler_mean"], dtype=np.float64))), name


def validate_parity(parity_dir: str, manifest: dict[str, dict],
                    models: dict[str, dict], n_images: int,
                    n_predictions: int) -> dict:
    images = load_json_model(os.path.join(parity_dir, "parity_images.json"))
    predictions = load_json_model(os.path.join(parity_dir, "parity_predictions.json"))
    if len(images) != n_images:
        raise SystemExit(
            f"parity_images.json has {len(images)} images, expected {n_images}"
        )
    if len(predictions) != n_predictions:
        raise SystemExit(
            f"parity_predictions.json has {len(predictions)} images, "
            f"expected {n_predictions}"
        )

    manifest_paths = {os.path.normpath(p) for p in manifest}
    for row in images:
        assert len(row["hsv_features"]) == 521, row["path"]
        assert len(row["hog_features"]) == 8100, row["path"]
        assert np.all(np.isfinite(np.asarray(row["hsv_features"], dtype=np.float64))), row["path"]
        assert np.all(np.isfinite(np.asarray(row["hog_features"], dtype=np.float64))), row["path"]
        if os.path.normpath(row["path"]) in manifest_paths:
            assert manifest[os.path.normpath(row["path"])]["label"] == row["label"], row["path"]
    paths = {row["path"] for row in predictions}
    assert len(paths) == len(predictions), "duplicate paths in parity_predictions.json"
    image_paths = {row["path"] for row in images}
    assert image_paths <= paths, "feature fixture images must also be in predictions fixture"
    for row in predictions:
        assert os.path.normpath(row["path"]) in manifest_paths, row["path"]
        for key in ("hsv_topk", "hog_topk"):
            model = models["hsv_logreg_rice" if key.startswith("hsv") else "hog_logreg_rice"]
            assert len(row[key]) == 4, (row["path"], key)
            assert row[key][0]["label"] == row[key.replace("topk", "top1")], row["path"]
            assert all(set(e) == {"label", "score"} for e in row[key]), row["path"]
            assert all(e["label"] in model["classes"] for e in row[key]), row["path"]
            scores = [e["score"] for e in row[key]]
            assert all(a >= b for a, b in zip(scores, scores[1:])), row["path"]
            assert abs(sum(scores) - 100.0) < 0.01, (row["path"], key, sum(scores))

    hsv_acc = float(np.mean([row["hsv_top1"] == row["label"] for row in predictions]))
    hog_acc = float(np.mean([row["hog_top1"] == row["label"] for row in predictions]))
    return {
        "n_images": len(images),
        "n_predictions": len(predictions),
        "hsv_accuracy": hsv_acc,
        "hog_accuracy": hog_acc,
    }


def check_feature_predictions(images: list[dict], models: dict[str, dict], k: int = 5) -> None:
    """Recompute top-1 from the stored (rounded) features and compare to labels."""
    for feature in ("hsv", "hog"):
        model = models["hsv_logreg_rice" if feature == "hsv" else "hog_logreg_rice"]
        matches = 0
        for row in images[:k]:
            feats = np.asarray(row[f"{feature}_features"], dtype=np.float64).reshape(1, -1)
            probs = predict_from_json(model, feats)
            pred = model["classes"][int(np.argmax(probs[0]))]
            matches += int(pred == row["label"])
        print(
            f"      {feature}: {matches}/{min(k, len(images))} top-1 match manifest label "
            f"on the first {min(k, len(images))} feature fixtures"
        )


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-dir", default=DEFAULT_DATA_DIR)
    ap.add_argument("--manifest", default=DEFAULT_MANIFEST)
    ap.add_argument("--models-dir", default=DEFAULT_MODELS_DIR)
    ap.add_argument("--parity-dir", default=DEFAULT_PARITY_DIR)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--test-size", type=float, default=0.2)
    ap.add_argument("--n-predictions", type=int, default=200)
    ap.add_argument("--n-feature-images", type=int, default=10)
    ap.add_argument("--no-parity", action="store_true")
    ap.add_argument(
        "--check-only",
        action="store_true",
        help="validate the existing model/parity JSON without retraining",
    )
    args = ap.parse_args()

    if args.check_only:
        manifest = load_manifest(args.manifest)
        models = {}
        for spec in MODEL_SPECS:
            path = os.path.join(args.models_dir, f"{spec['name']}.json")
            if not os.path.isfile(path):
                raise SystemExit(f"missing model file: {path}")
            model = load_json_model(path)
            n_features = 521 if spec["feature"] == "hsv" else 8100
            validate_model(model, spec["feature"], n_features)
            models[spec["name"]] = model
            print(f"{spec['name']}: shapes OK ({os.path.getsize(path)/1024:.1f} KiB)")
        summary = validate_parity(
            args.parity_dir, manifest, models,
            args.n_feature_images, args.n_predictions,
        )
        images = load_json_model(os.path.join(args.parity_dir, "parity_images.json"))
        check_feature_predictions(images, models, k=5)
        print(
            f"top-1 accuracy on {summary['n_predictions']} parity images: "
            f"hsv={summary['hsv_accuracy']:.4f} hog={summary['hog_accuracy']:.4f}"
        )
        return

    t_start = time.time()
    trained_at = (
        datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    )

    print(f"[1/6] reading dataset: {args.data_dir}", flush=True)
    manifest = load_manifest(args.manifest)
    ds = discover_dataset(args.data_dir, manifest)
    n = len(ds["y"])
    print(
        f"      {n} images, {len(ds['counts'])} classes, "
        f"{len(set(ds['groups']))} groups, counts={dict(ds['counts'])}",
        flush=True,
    )

    print("[2/6] extracting HSV (521) + HOG (8100) features ...", flush=True)
    X = extract_features(ds["paths"])
    print(f"      X_hsv={X['hsv'].shape} X_hog={X['hog'].shape}", flush=True)

    print(
        f"[3/6] evaluating grouped {int((1-args.test_size)*100)}/{int(args.test_size*100)} "
        f"and random 80/20 ...",
        flush=True,
    )
    y = ds["y"]
    groups = ds["groups"]
    gss = GroupShuffleSplit(n_splits=1, test_size=args.test_size, random_state=args.seed)
    g_train, g_test = next(gss.split(X["hsv"], y, groups))
    sss = StratifiedShuffleSplit(n_splits=1, test_size=args.test_size, random_state=args.seed)
    r_train, r_test = next(sss.split(X["hsv"], y))

    print(
        f"      grouped: n_test={len(g_test)} test_groups="
        f"{[str(g) for g in sorted(set(groups[g_test]))]}",
        flush=True,
    )

    metrics: dict[str, dict] = {}
    for spec in MODEL_SPECS:
        Xf = X[spec["feature"]]
        print(f"      {spec['name']} ...", flush=True)
        grouped = fit_eval(Xf, y, g_train, g_test, spec["with_mean"])
        print(
            f"        grouped acc={grouped['accuracy']:.4f} "
            f"macroF1={grouped['macro_f1']:.4f}",
            flush=True,
        )
        random_eval = fit_eval(Xf, y, r_train, r_test, spec["with_mean"])
        print(
            f"        random  acc={random_eval['accuracy']:.4f} "
            f"macroF1={random_eval['macro_f1']:.4f}",
            flush=True,
        )
        metrics[spec["name"]] = {"grouped_80_20": grouped, "random_80_20": random_eval}

    print("[4/6] fitting final models on all data and exporting JSON ...", flush=True)
    models: dict[str, dict] = {}
    model_paths: dict[str, str] = {}
    for spec in MODEL_SPECS:
        scaler, clf = fit_final(X[spec["feature"]], y, spec["with_mean"])
        payload = export_model(spec, scaler, clf, metrics[spec["name"]], trained_at)
        path = os.path.join(args.models_dir, f"{spec['name']}.json")
        size = write_json(path, payload)
        models[spec["name"]] = payload
        model_paths[spec["name"]] = path
        train_pred = clf.predict(scaler.transform(X[spec["feature"]]))
        train_acc = float(accuracy_score(y, train_pred))
        print(
            f"      {path}  {size/1024:.1f} KiB  "
            f"coef={np.asarray(payload['coef']).shape}  train_acc={train_acc:.4f}  "
            f"n_iter={int(np.max(clf.n_iter_))}",
            flush=True,
        )

    parity_sizes = None
    if not args.no_parity:
        print("[5/6] writing parity fixtures ...", flush=True)
        parity_sizes = write_parity(
            args.parity_dir, ds, X, models,
            args.n_predictions, args.n_feature_images, args.seed,
        )
        print(
            f"      {os.path.join(args.parity_dir, 'parity_images.json')}  "
            f"{parity_sizes[0]/1024:.1f} KiB",
            flush=True,
        )
        print(
            f"      {os.path.join(args.parity_dir, 'parity_predictions.json')}  "
            f"{parity_sizes[1]/1024:.1f} KiB",
            flush=True,
        )
    else:
        print("[5/6] parity fixtures skipped (--no-parity)", flush=True)

    print("[6/6] reloading exported JSON and validating ...", flush=True)
    for spec in MODEL_SPECS:
        loaded = load_json_model(model_paths[spec["name"]])
        validate_model(loaded, spec["feature"], X[spec["feature"]].shape[1])
        models[spec["name"]] = loaded
        print(f"      {spec['name']}: shapes OK", flush=True)

    if not args.no_parity:
        summary = validate_parity(
            args.parity_dir, manifest, models,
            args.n_feature_images, args.n_predictions,
        )
        images = load_json_model(os.path.join(args.parity_dir, "parity_images.json"))
        check_feature_predictions(images, models, k=5)
        print(
            f"      top-1 accuracy on {summary['n_predictions']} parity images: "
            f"hsv={summary['hsv_accuracy']:.4f} hog={summary['hog_accuracy']:.4f}",
            flush=True,
        )
        print(
            f"      parity total: "
            f"{(parity_sizes[0] + parity_sizes[1])/1024:.1f} KiB",
            flush=True,
        )

    print("\nsummary", flush=True)
    for spec in MODEL_SPECS:
        m = models[spec["name"]]["metrics"]
        print(
            f"  {spec['name']:<20} "
            f"grouped acc={m['grouped_80_20']['accuracy']:.4f} "
            f"f1={m['grouped_80_20']['macro_f1']:.4f}  |  "
            f"random acc={m['random_80_20']['accuracy']:.4f} "
            f"f1={m['random_80_20']['macro_f1']:.4f}  |  "
            f"{os.path.getsize(model_paths[spec['name']])/1024:.1f} KiB"
        )
    if not args.no_parity:
        for name in ("parity_images.json", "parity_predictions.json"):
            p = os.path.join(args.parity_dir, name)
            print(f"  {name:<28} {os.path.getsize(p)/1024:.1f} KiB")
    print(f"\ndone in {time.time() - t_start:.1f}s", flush=True)


if __name__ == "__main__":
    main()
