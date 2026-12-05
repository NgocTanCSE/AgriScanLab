#!/usr/bin/env python3
"""Train the classical baselines for AgriScan Lab.

Examples
--------
    python research/scripts/train_classical.py \
        --data-dir .research_data/benh_lua/"Rice Leaf Disease Images" \
        --model hsv_svm

Outputs (gitignored):
    research/outputs/models/<name>/model.joblib
    research/outputs/models/<name>/meta.json
    research/outputs/metrics/<name>.json

The script deliberately keeps the split honest: the default evaluation is a
grouped 80/20 split by the original capture prefix (BLAST1_001.jpg -> BLAST1).
A random split is reported only as a leakage comparison, never as the main
score.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime, timezone

import cv2
import joblib
import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GroupShuffleSplit, StratifiedShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import SGDClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from lab_ml.features import hsv_features, hog_features  # noqa: E402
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


def group_of(filename: str) -> str:
    base = os.path.splitext(os.path.basename(filename))[0]
    m = re.match(r"^(.*?)[_-]?\d+$", base)
    return m.group(1) if m else base


def load_dataset(root: str, feature_kind: str):
    X, y, groups, paths = [], [], [], []
    for folder, label in FOLDER_TO_CLASS.items():
        d = os.path.join(root, folder)
        if not os.path.isdir(d):
            raise SystemExit(f"missing class folder: {d}")
        for fn in sorted(os.listdir(d)):
            p = os.path.join(d, fn)
            img = cv2.imread(p, cv2.IMREAD_COLOR)
            if img is None:
                continue
            if feature_kind == "hsv_svm":
                feat = hsv_features(img)
            else:
                feat = hog_features(img)
            X.append(feat)
            y.append(CLASSES.index(label))
            groups.append(group_of(fn))
            paths.append(p)
    return np.vstack(X), np.asarray(y), np.asarray(groups), paths


def make_model(kind: str):
    if kind == "hsv_svm":
        return make_pipeline(
            StandardScaler(),
            SVC(kernel="rbf", C=10, gamma="scale", probability=True, random_state=42),
        )
    return make_pipeline(
        StandardScaler(with_mean=False),
        SGDClassifier(loss="log_loss", alpha=1e-4, max_iter=1000, tol=1e-3, random_state=42),
    )


def evaluate(model, Xtr, ytr, Xte, yte, class_names):
    model.fit(Xtr, ytr)
    pred = model.predict(Xte)
    return {
        "accuracy": float(accuracy_score(yte, pred)),
        "macro_f1": float(f1_score(yte, pred, average="macro")),
        "n_test": int(len(yte)),
        "confusion": confusion_matrix(yte, pred, labels=list(range(len(class_names)))).tolist(),
        "per_class": classification_report(
            yte, pred, labels=list(range(len(class_names))),
            target_names=class_names, output_dict=True, zero_division=0,
        ),
    }, pred


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=os.path.join(REPO_ROOT, ".research_data", "benh_lua", "Rice Leaf Disease Images"))
    ap.add_argument("--model", default="hsv_svm", choices=["hsv_svm", "hog_svm"])
    ap.add_argument("--name", default=None)
    ap.add_argument("--version", default="0.1.0")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--test-size", type=float, default=0.2)
    ap.add_argument("--out-dir", default=os.path.join(REPO_ROOT, "research", "outputs"))
    args = ap.parse_args()

    name = args.name or f"{args.model}_rice"
    class_names = [DISPLAY_LABELS[c] for c in CLASSES]
    print(f"[1/4] loading {args.data_dir} ...", flush=True)
    t0 = time.time()
    X, y, groups, paths = load_dataset(args.data_dir, args.model)
    print(f"      X={X.shape} classes={Counter(y.tolist())} groups={len(set(groups))}", flush=True)

    print("[2/4] grouped 80/20 evaluation ...", flush=True)
    gss = GroupShuffleSplit(n_splits=1, test_size=args.test_size, random_state=args.seed)
    tr, te = next(gss.split(X, y, groups))
    grouped, _ = evaluate(make_model(args.model), X[tr], y[tr], X[te], y[te], class_names)
    print(f"      grouped acc={grouped['accuracy']:.4f} macroF1={grouped['macro_f1']:.4f}", flush=True)

    print("[3/4] random 80/20 evaluation (leakage comparison only) ...", flush=True)
    sss = StratifiedShuffleSplit(n_splits=1, test_size=args.test_size, random_state=args.seed)
    tr2, te2 = next(sss.split(X, y))
    random_split, _ = evaluate(make_model(args.model), X[tr2], y[tr2], X[te2], y[te2], class_names)
    print(f"      random  acc={random_split['accuracy']:.4f} macroF1={random_split['macro_f1']:.4f}", flush=True)

    print("[4/4] fitting final model on all data + saving ...", flush=True)
    final = make_model(args.model)
    final.fit(X, y)

    model_dir = os.path.join(args.out_dir, "models", name)
    metrics_dir = os.path.join(args.out_dir, "metrics")
    os.makedirs(model_dir, exist_ok=True)
    os.makedirs(metrics_dir, exist_ok=True)

    model_path = os.path.join(model_dir, "model.joblib")
    joblib.dump(final, model_path)

    meta = {
        "name": name,
        "version": args.version,
        "kind": args.model,
        "crop": "rice",
        "classes": CLASSES,
        "display_labels": {c: DISPLAY_LABELS[c] for c in CLASSES},
        "scientific_names": {c: SCIENTIFIC_NAMES.get(c, "") for c in CLASSES},
        "recommendations": {c: RECOMMENDATIONS.get(c, "") for c in CLASSES},
        "severity": {c: SEVERITY_BY_LABEL.get(c, "warning") for c in CLASSES},
        "input_size": 128,
        "features": "hsv_8x8x8 + color moments" if args.model == "hsv_svm" else "hog_128_8x8_2x2_9",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "n_train": int(len(y)),
        "n_groups": int(len(set(groups))),
        "metrics": {
            "grouped_80_20": grouped,
            "random_80_20": random_split,
        },
    }
    with open(os.path.join(model_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    with open(os.path.join(metrics_dir, f"{name}.json"), "w", encoding="utf-8") as f:
        json.dump(meta["metrics"], f, ensure_ascii=False, indent=2)

    print(f"      saved {model_path} ({os.path.getsize(model_path)/1e6:.1f} MB)", flush=True)
    print(f"      saved {model_dir}/meta.json", flush=True)
    print(f"      done in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
