#!/usr/bin/env python3
"""Independent hold-out evaluation for the Rust-lab models.

This is deliberately separate from export_rust_models.py's final model fit:
  * grouped 80/20: train on capture groups, test on unseen capture groups
  * random 80/20: leakage comparison only
  * external: 53 Vietnamese web images (01/02/03 -> 3 disease classes)

Output: research/outputs/metrics/holdout_eval.json
Run: python3 research/scripts/evaluate_holdout.py
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter

import cv2
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import GroupShuffleSplit, StratifiedShuffleSplit
from sklearn.preprocessing import StandardScaler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "research", "scripts"))
sys.path.insert(0, REPO_ROOT)

import export_rust_models as ex  # noqa: E402
from lab_ml.features import hsv_features, hog_features  # noqa: E402

DATA_DIR = os.path.join(REPO_ROOT, ".research_data", "benh_lua", "Rice Leaf Disease Images")
MANIFEST = os.path.join(REPO_ROOT, "research", "data", "manifests", "rice_leaf.csv")
VN_DIR = os.path.join(REPO_ROOT, ".research_data", "dsvn_dl", "test_VN")
MODEL_DIR = os.path.join(REPO_ROOT, "rust_lab", "models")
OUT = os.path.join(REPO_ROOT, "research", "outputs", "metrics", "holdout_eval.json")
VN_MAP = {"01": "brown_spot", "02": "blast", "03": "bacterial_blight"}


def metrics_for(y_true, y_pred, classes):
    labels = list(range(len(classes)))
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "n": int(len(y_true)),
        "confusion": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
        "per_class": classification_report(
            y_true, y_pred, labels=labels, target_names=classes,
            output_dict=True, zero_division=0,
        ),
    }


def fit_predict(X, y, train_idx, test_idx, with_mean):
    scaler = StandardScaler(with_mean=with_mean)
    X_train = scaler.fit_transform(X[train_idx])
    X_test = scaler.transform(X[test_idx])
    clf = ex.make_classifier()
    clf.fit(X_train, y[train_idx])
    return clf.predict(X_test)


def load_vn():
    paths, labels = [], []
    for folder, label in VN_MAP.items():
        d = os.path.join(VN_DIR, folder)
        for fn in sorted(os.listdir(d)):
            p = os.path.join(d, fn)
            img = cv2.imread(p, cv2.IMREAD_COLOR)
            if img is None:
                continue
            paths.append(p)
            labels.append(label)
    return paths, labels


def main():
    classes = list(ex.CLASSES)
    print("[1/4] dataset + features", flush=True)
    ds = ex.discover_dataset(DATA_DIR, ex.load_manifest(MANIFEST))
    X = ex.extract_features(ds["paths"])
    y, groups = ds["y"], ds["groups"]
    print(f"      n={len(y)} groups={len(set(groups))}", flush=True)

    gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=0)
    g_train, g_test = next(gss.split(X["hsv"], y, groups))
    sss = StratifiedShuffleSplit(n_splits=1, test_size=0.2, random_state=0)
    r_train, r_test = next(sss.split(X["hsv"], y))

    results = {}
    print("[2/4] grouped / random evaluation", flush=True)
    for spec in ex.MODEL_SPECS:
        Xf = X[spec["feature"]]
        for split_name, train_idx, test_idx in [
            ("grouped_80_20", g_train, g_test),
            ("random_80_20", r_train, r_test),
        ]:
            pred = fit_predict(Xf, y, train_idx, test_idx, spec["with_mean"])
            m = metrics_for(y[test_idx], pred, classes)
            results[f"{spec['name']}::{split_name}"] = m
            print(
                f"      {spec['name']:16s} {split_name:14s} "
                f"n={m['n']:4d} acc={m['accuracy']:.4f} "
                f"macroF1={m['macro_f1']:.4f} balAcc={m['balanced_accuracy']:.4f}",
                flush=True,
            )

    print("[3/4] external Vietnamese set (3 disease classes, no healthy)", flush=True)
    vn_paths, vn_labels = load_vn()
    vn_labels_idx = np.asarray([classes.index(x) for x in vn_labels])
    vn_hsv = np.vstack([hsv_features(cv2.imread(p, cv2.IMREAD_COLOR)) for p in vn_paths])
    vn_hog = np.vstack([hog_features(cv2.imread(p, cv2.IMREAD_COLOR)) for p in vn_paths])
    for model_name, feature in [("hsv_logreg_rice", "hsv"), ("hog_logreg_rice", "hog")]:
        model = ex.load_json_model(os.path.join(MODEL_DIR, f"{model_name}.json"))
        probs = ex.predict_from_json(model, vn_hsv if feature == "hsv" else vn_hog)
        pred = np.argmax(probs, axis=1)
        m = metrics_for(vn_labels_idx, pred, classes)
        results[f"{model_name}::external_vn"] = m
        print(
            f"      {model_name:16s} external_vn    "
            f"n={m['n']:4d} acc={m['accuracy']:.4f} "
            f"macroF1={m['macro_f1']:.4f} balAcc={m['balanced_accuracy']:.4f}",
            flush=True,
        )

    print("[4/4] writing", OUT, flush=True)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: {"acc": round(v["accuracy"], 4), "macro_f1": round(v["macro_f1"], 4)}
                      for k, v in results.items()}, ensure_ascii=False, indent=2))
    print("done")


if __name__ == "__main__":
    main()
