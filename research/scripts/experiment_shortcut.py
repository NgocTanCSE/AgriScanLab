#!/usr/bin/env python3
"""Shortcut / robustness probes for the topic-15 rice-leaf study.

The baseline results (HSV 99.93 %, HOG 66.59 % grouped) only show that the
models work in-domain.  These probes test *what* they use:

  1. hist_only   - 512-bin HSV histogram, colour moments removed
  2. shuffle     - pixels randomly permuted (histogram identical by construction)
  3. center50    - centre 50 % crop (lesion detail kept, framing removed)
  4. border15    - outer 15 % band (framing/background kept, leaf centre removed)
  5. grid4       - 4x4 mean/std colour grid (coarse scene layout, no lesion detail)

Plus calibration (ECE), McNemar tests, per-capture-group accuracy and a
healthy-class external check on 21 real Vietnamese healthy leaf photos.

Outputs
-------
research/outputs/metrics/shortcut_experiments.json
docs/lab/figures/attribution.png
docs/lab/figures/probe_accuracy.png

Run: python3 research/scripts/experiment_shortcut.py
"""
from __future__ import annotations

import json
import math
import os
import sys
from collections import Counter

import cv2
import numpy as np
from scipy.stats import binomtest
from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import StandardScaler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "research", "scripts"))
sys.path.insert(0, REPO_ROOT)

import export_rust_models as ex  # noqa: E402
from lab_ml.features import hog_features, hsv_features, resize_bgr  # noqa: E402

DATA_DIR = os.path.join(REPO_ROOT, ".research_data", "benh_lua", "Rice Leaf Disease Images")
MANIFEST = os.path.join(REPO_ROOT, "research", "data", "manifests", "rice_leaf.csv")
VN_DIR = os.path.join(REPO_ROOT, ".research_data", "dsvn_dl", "test_VN")
MODEL_DIR = os.path.join(REPO_ROOT, "rust_lab", "models")
CACHE = os.path.join(REPO_ROOT, "research", "outputs", "features_cache.npz")
FIG_DIR = os.path.join(REPO_ROOT, "docs", "lab", "figures")
OUT = os.path.join(REPO_ROOT, "research", "outputs", "metrics", "shortcut_experiments.json")
CLASSES = list(ex.CLASSES)


# ── helpers ──────────────────────────────────────────────────────────────
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    ez = np.exp(z)
    return ez / ez.sum(axis=1, keepdims=True)


def expected_calibration_error(probs: np.ndarray, truth: np.ndarray, bins: int = 15) -> float:
    conf = probs.max(axis=1)
    correct = (probs.argmax(axis=1) == truth).astype(np.float32)
    ece = 0.0
    for m in range(bins):
        lo, hi = m / bins, (m + 1) / bins
        sel = (conf > lo) & (conf <= hi)
        if sel.sum() == 0:
            continue
        ece += (sel.sum() / len(conf)) * abs(correct[sel].mean() - conf[sel].mean())
    return float(ece)


def hsv_stats_from_pixels(hsv: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """512-bin HSV histogram + 9 moments of the selected pixels."""
    sel = hsv[mask]
    if sel.size == 0:
        sel = hsv.reshape(-1, 3)
    hist, _ = np.histogramdd(
        sel.astype(np.float32),
        bins=(8, 8, 8),
        range=((0, 180), (0, 256), (0, 256)),
    )
    hist = hist.astype(np.float32).ravel()
    total = float(hist.sum())
    if total > 0:
        hist /= total
    moments = []
    for ch in range(3):
        v = sel[:, ch].astype(np.float32)
        mean = float(v.mean())
        std = float(v.std())
        skew = float(np.mean((v - mean) ** 3))
        moments.extend([mean, std, skew])
    return np.concatenate([hist, np.asarray(moments, dtype=np.float32)])


def grid_features(img_bgr: np.ndarray, size: int = 128, cells: int = 4) -> np.ndarray:
    """Coarse 4x4 colour layout: mean + std of H, S, V per cell (96 dims)."""
    img = resize_bgr(img_bgr, size)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)
    step = size // cells
    feats = []
    for cy in range(cells):
        for cx in range(cells):
            cell = hsv[cy * step:(cy + 1) * step, cx * step:(cx + 1) * step]
            for ch in range(3):
                feats.append(float(cell[:, :, ch].mean()))
                feats.append(float(cell[:, :, ch].std()))
    return np.asarray(feats, dtype=np.float32) / 255.0


def parse_attribution(model: dict, img_bgr: np.ndarray):
    """Per-pixel linear contribution of each colour bin to the predicted class."""
    img = resize_bgr(img_bgr, 128)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    h = np.minimum((hsv[:, :, 0].astype(np.int32) * 8) // 180, 7)
    s = np.minimum((hsv[:, :, 1].astype(np.int32) * 8) // 256, 7)
    v = np.minimum((hsv[:, :, 2].astype(np.int32) * 8) // 256, 7)
    bins = h * 64 + s * 8 + v
    coef = np.asarray(model["coef"], dtype=np.float32)
    scale = np.asarray(model["scaler_scale"], dtype=np.float32)
    mean = np.asarray(model["scaler_mean"], dtype=np.float32)
    weights = coef[:, :512] / np.maximum(scale[:512], 1e-8)  # (4, 512)
    hist = (np.bincount(bins.ravel(), minlength=512) / bins.size).astype(np.float32)
    z = (hist[:512] - mean[:512]) / np.maximum(scale[:512], 1e-8)
    logits = coef[:, :512] @ z + np.asarray(model["intercept"])
    pred = int(np.argmax(logits))
    attr = weights[pred][bins]  # per-pixel term; the mean/scale offset is constant
    return pred, attr


# ── main ─────────────────────────────────────────────────────────────────
def main() -> None:
    print("[1/6] dataset + cached features", flush=True)
    ds = ex.discover_dataset(DATA_DIR, ex.load_manifest(MANIFEST))
    y, groups, paths = ds["y"], ds["groups"], ds["paths"]
    n = len(y)

    if os.path.isfile(CACHE):
        z = np.load(CACHE)
        X_hsv, X_hog = z["hsv"], z["hog"]
        print(f"      cache hit {CACHE}  {X_hsv.shape} {X_hog.shape}", flush=True)
    else:
        feats = ex.extract_features(paths)
        X_hsv, X_hog = feats["hsv"], feats["hog"]
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        np.savez_compressed(CACHE, hsv=X_hsv, hog=X_hog)
        print(f"      saved {CACHE}", flush=True)

    gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=0)
    train_idx, test_idx = next(gss.split(np.zeros((n, 1)), y, groups))
    y_tr, y_te = y[train_idx], y[test_idx]

    print("[2/6] spatial / colour probes (HSV family)", flush=True)
    probe_paths = {
        "full": None,       # cached baseline features
        "hist_only": None,  # first 512 dims of the baseline
        "center50": [],
        "border15": [],
        "grid4": [],
    }
    for i, p in enumerate(paths):
        img = cv2.imread(p, cv2.IMREAD_COLOR)
        h, w = img.shape[:2]
        # center 50 % of the shorter side
        side = max(8, int(min(h, w) * 0.5))
        cy, cx = h // 2, w // 2
        crop = img[max(0, cy - side // 2):cy + side // 2, max(0, cx - side // 2):cx + side // 2]
        probe_paths["center50"].append(hsv_features(crop))

        # outer 15 % band
        small = cv2.resize(img, (128, 128), interpolation=cv2.INTER_AREA)
        mask = np.zeros((128, 128), dtype=bool)
        mask[:20, :] = mask[-20:, :] = mask[:, :20] = mask[:, -20:] = True
        probe_paths["border15"].append(hsv_stats_from_pixels(cv2.cvtColor(small, cv2.COLOR_BGR2HSV), mask))

        probe_paths["grid4"].append(grid_features(img))
        if (i + 1) % 1000 == 0:
            print(f"      {i + 1}/{n}", flush=True)

    probe_paths["center50"] = np.vstack(probe_paths["center50"])
    probe_paths["border15"] = np.vstack(probe_paths["border15"])
    probe_paths["grid4"] = np.vstack(probe_paths["grid4"])

    results: dict[str, dict] = {}
    preds: dict[str, np.ndarray] = {}
    for name, X in [
        ("full", X_hsv),
        ("hist_only", X_hsv[:, :512]),
        ("center50", probe_paths["center50"]),
        ("border15", probe_paths["border15"]),
        ("grid4", probe_paths["grid4"]),
    ]:
        scaler = StandardScaler(with_mean=True)
        Xtr = scaler.fit_transform(X[train_idx])
        Xte = scaler.transform(X[test_idx])
        clf = ex.make_classifier()
        clf.fit(Xtr, y_tr)
        pred = clf.predict(Xte)
        preds[name] = pred
        acc = accuracy_score(y_te, pred)
        k = int(round(acc * len(y_te)))
        lo, hi = wilson(k, len(y_te))
        results[name] = {
            "accuracy": float(acc),
            "macro_f1": float(f1_score(y_te, pred, average="macro")),
            "balanced_accuracy": float(balanced_accuracy_score(y_te, pred)),
            "wilson_95": [lo, hi],
            "n_test": int(len(y_te)),
            "dims": int(X.shape[1]),
        }
        print(
            f"      {name:10s} dims={X.shape[1]:5d} acc={acc:.4f} "
            f"[{lo:.3f},{hi:.3f}] macroF1={results[name]['macro_f1']:.4f}",
            flush=True,
        )

    print("[3/6] pixel shuffle sanity check", flush=True)
    rng = np.random.default_rng(0)
    same = 0
    tested = 0
    hist_max_diff = 0.0
    for i in range(0, n, 25):
        img = cv2.imread(paths[i], cv2.IMREAD_COLOR)
        small = resize_bgr(img, 128)
        flat = small.reshape(-1, 3).copy()
        rng.shuffle(flat)
        shuffled = flat.reshape(128, 128, 3)
        f0, f1 = hsv_features(small), hsv_features(shuffled)
        hist_max_diff = max(hist_max_diff, float(np.abs(f0[:512] - f1[:512]).max()))
        tested += 1
    results["shuffle"] = {
        "checked_images": tested,
        "max_histogram_abs_diff": hist_max_diff,
        "identical_by_construction": bool(hist_max_diff < 1e-6),
        "note": "HSV histogram is order-invariant, so shuffled images give identical features.",
    }
    print(f"      checked={tested} max|Δhist|={hist_max_diff:.2e}", flush=True)

    print("[4/6] calibration + paired tests", flush=True)
    ece = {}
    probs = {}
    for name, X, with_mean in [("hsv", X_hsv, True), ("hog", X_hog, False)]:
        scaler = StandardScaler(with_mean=with_mean)
        Xtr = scaler.fit_transform(X[train_idx])
        Xte = scaler.transform(X[test_idx])
        clf = ex.make_classifier()
        clf.fit(Xtr, y_tr)
        p = softmax(clf.decision_function(Xte))
        probs[name] = p
        pred = p.argmax(axis=1)
        preds[name] = pred
        conf = p.max(axis=1)
        correct = (pred == y_te).astype(np.float32)
        ece_val = 0.0
        for m in range(15):
            lo, hi = m / 15, (m + 1) / 15
            sel = (conf > lo) & (conf <= hi)
            if sel.sum() == 0:
                continue
            ece_val += (sel.sum() / len(conf)) * abs(correct[sel].mean() - conf[sel].mean())
        ece[name] = {
            "ece_15": float(ece_val),
            "mean_confidence": float(conf.mean()),
            "accuracy": float(correct.mean()),
            "nll": float(-np.log(np.clip(p[np.arange(len(y_te)), y_te], 1e-12, 1)).mean()),
        }
        print(f"      {name} ECE={ece_val:.4f} conf={conf.mean():.4f}", flush=True)

    def mcnemar(a: np.ndarray, b: np.ndarray, truth: np.ndarray) -> dict:
        ca, cb = a == truth, b == truth
        n01 = int(np.sum(ca & ~cb))  # A right, B wrong
        n10 = int(np.sum(~ca & cb))  # B right, A wrong
        if n01 + n10 == 0:
            p_exact = 1.0
        else:
            p_exact = float(binomtest(min(n01, n10), n01 + n10, 0.5).pvalue)
        chi2 = (abs(n01 - n10) - 1) ** 2 / (n01 + n10) if n01 + n10 else 0.0
        return {"a_correct_b_wrong": n01, "b_correct_a_wrong": n10,
                "chi2_continuity": float(chi2), "p_exact": p_exact}

    mcnemar_out = {
        "grouped_80_20": mcnemar(preds["hsv"], preds["hog"], y_te),
    }

    vn_paths, vn_labels = [], []
    VN_MAP = {"01": "brown_spot", "02": "blast", "03": "bacterial_blight"}
    for folder, label in VN_MAP.items():
        d = os.path.join(VN_DIR, folder)
        for fn in sorted(os.listdir(d)):
            p = os.path.join(d, fn)
            img = cv2.imread(p, cv2.IMREAD_COLOR)
            if img is None:
                continue
            vn_paths.append(p)
            vn_labels.append(CLASSES.index(label))
    vn_y = np.asarray(vn_labels)
    vn_hsv = np.vstack([hsv_features(cv2.imread(p, cv2.IMREAD_COLOR)) for p in vn_paths])
    vn_hog = np.vstack([hog_features(cv2.imread(p, cv2.IMREAD_COLOR)) for p in vn_paths])

    vn_preds = {}
    vn_probs = {}
    for name, feature, path in [("hsv", vn_hsv, "hsv_logreg_rice.json"),
                                ("hog", vn_hog, "hog_logreg_rice.json")]:
        model = ex.load_json_model(os.path.join(MODEL_DIR, path))
        p = ex.predict_from_json(model, feature)
        vn_preds[name] = p.argmax(axis=1)
        vn_probs[name] = p
        correct = int((vn_preds[name] == vn_y).sum())
        lo, hi = wilson(correct, len(vn_y))
        conf = p.max(axis=1)
        m = {
            "accuracy": float(accuracy_score(vn_y, vn_preds[name])),
            "macro_f1": float(f1_score(vn_y, vn_preds[name], average="macro")),
            "n": int(len(vn_y)),
            "wilson_95": [lo, hi],
            "mean_confidence": float(conf.mean()),
            "confidence_gap": float(conf.mean() - accuracy_score(vn_y, vn_preds[name])),
            "pred_counts": dict(Counter(CLASSES[i] for i in vn_preds[name])),
        }
        results[f"external_{name}"] = m
        print(f"      external {name} acc={m['accuracy']:.4f} [{lo:.3f},{hi:.3f}] "
              f"conf={m['mean_confidence']:.4f}", flush=True)
    mcnemar_out["external_vn"] = mcnemar(vn_preds["hsv"], vn_preds["hog"], vn_y)

    per_group = {}
    for name in ("hsv", "hog"):
        rows = []
        for g in sorted(set(groups[test_idx])):
            sel = groups[test_idx] == g
            acc_g = float((preds[name][sel] == y_te[sel]).mean())
            rows.append({"group": str(g), "n": int(sel.sum()), "accuracy": acc_g})
        per_group[name] = sorted(rows, key=lambda r: -r["n"])
        print(f"      {name} per-group acc: " +
              ", ".join(f"{r['group']}={r['accuracy']:.3f}({r['n']})" for r in rows), flush=True)

    print("[5/6] healthy external check (21 images, class absent from model)", flush=True)
    healthy_dir = os.path.join(VN_DIR, "04")
    healthy = []
    for fn in sorted(os.listdir(healthy_dir)):
        p = os.path.join(healthy_dir, fn)
        img = cv2.imread(p, cv2.IMREAD_COLOR)
        if img is None:
            continue
        f_hsv = hsv_features(img)
        f_hog = hog_features(img)
        entry = {"file": fn}
        for name, feature, path in [("hsv", f_hsv, "hsv_logreg_rice.json"),
                                    ("hog", f_hog, "hog_logreg_rice.json")]:
            model = ex.load_json_model(os.path.join(MODEL_DIR, path))
            prob = ex.predict_from_json(model, feature[None, :])[0]
            entry[name] = {
                "pred": CLASSES[int(np.argmax(prob))],
                "confidence": float(np.max(prob)),
                "top2": [CLASSES[int(i)] for i in np.argsort(prob)[::-1][:2]],
            }
        healthy.append(entry)

    healthy_summary = {}
    for name in ("hsv", "hog"):
        confs = [h[name]["confidence"] for h in healthy]
        counts = Counter(h[name]["pred"] for h in healthy)
        healthy_summary[name] = {
            "n": len(healthy),
            "pred_counts": dict(counts),
            "mean_confidence": float(np.mean(confs)),
            "min_confidence": float(np.min(confs)),
            "max_confidence": float(np.max(confs)),
            "flagged_disease": int(sum(1 for h in healthy if h[name]["pred"] != "healthy")),
        }
        print(f"      {name}: {healthy_summary[name]['flagged_disease']}/{len(healthy)} "
              f"flagged disease, mean conf={healthy_summary[name]['mean_confidence']:.3f}", flush=True)

    print("[6/6] attribution maps + summary figure", flush=True)
    model = ex.load_json_model(os.path.join(MODEL_DIR, "hsv_logreg_rice.json"))
    # four test images, one per class, highest-confidence correct prediction
    chosen = []
    for ci in range(len(CLASSES)):
        cand = [j for j in test_idx if y[j] == ci]
        best, best_p = None, -1.0
        for j in cand[:60]:
            pred, attr = parse_attribution(model, cv2.imread(paths[j], cv2.IMREAD_COLOR))
            if pred != ci:
                continue
            # prefer images with a wide spread of attribution (visible context)
            p = float(np.percentile(attr, 99) - np.percentile(attr, 1))
            if p > best_p:
                best, best_p = j, p
        if best is not None:
            chosen.append(best)

    tiles = []
    for j in chosen:
        img = cv2.resize(cv2.imread(paths[j], cv2.IMREAD_COLOR), (240, 240), interpolation=cv2.INTER_AREA)
        pred, attr = parse_attribution(model, img)
        lo, hi = np.percentile(attr, 2), np.percentile(attr, 98)
        norm = np.clip((attr - lo) / (hi - lo + 1e-8), 0, 1)
        norm = cv2.resize(norm, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST)
        heat = cv2.applyColorMap((norm * 255).astype(np.uint8), cv2.COLORMAP_JET)
        overlay = cv2.addWeighted(img, 0.55, heat, 0.45, 0)
        tiles.append((img, overlay, CLASSES[pred]))

    rows = []
    for img, overlay, label in tiles:
        for tile in (img, overlay):
            t = tile.copy()
            cv2.putText(t, label, (6, 232), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 2, cv2.LINE_AA)
            cv2.putText(t, label, (6, 232), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
            rows.append(t)
    figure = np.vstack([np.hstack(rows[i:i + 2]) for i in range(0, len(rows), 2)])
    os.makedirs(FIG_DIR, exist_ok=True)
    cv2.imwrite(os.path.join(FIG_DIR, "attribution.png"), figure)

    # summary bar chart for the probe accuracies
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        order = [
            ("full", "Ảnh đầy đủ (521)"),
            ("hist_only", "Chỉ histogram màu (512)"),
            ("border15", "Chỉ viền 15% khung (521)"),
            ("center50", "Crop giữa 50% (521)"),
            ("grid4", "Lưới màu 4×4 (96)"),
        ]
        names = [label for key, label in order if key in results]
        vals = [results[key]["accuracy"] * 100 for key, _ in order if key in results]
        fig, ax = plt.subplots(figsize=(7.2, 3.2), dpi=160)
        bars = ax.barh(names[::-1], vals[::-1], color="#2E7D55", height=0.55)
        ax.axvline(results["external_hog"]["accuracy"] * 100, color="#B3261E",
                   linestyle="--", linewidth=1.2,
                   label=f"HOG ngoài miền ({results['external_hog']['accuracy']*100:.1f}%)")
        for bar, v in zip(bars, vals[::-1]):
            ax.text(min(v + 1, 99), bar.get_y() + bar.get_height() / 2, f"{v:.2f}%",
                    va="center", fontsize=8)
        ax.set_xlim(0, 105)
        ax.set_xlabel("Accuracy grouped 80/20 (%)")
        ax.legend(loc="lower right", fontsize=8)
        ax.grid(axis="x", alpha=0.25)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        fig.tight_layout()
        fig.savefig(os.path.join(FIG_DIR, "probe_accuracy.png"))
        plt.close(fig)
        print("      wrote probe_accuracy.png", flush=True)
    except Exception as exc:  # pragma: no cover - figure is optional
        print(f"      [warn] probe chart skipped: {exc}", flush=True)

    payload = {
        "probes": results,
        "calibration": ece,
        "mcnemar": mcnemar_out,
        "per_group": per_group,
        "healthy_external": {"summary": healthy_summary, "per_image": healthy},
        "meta": {
            "split": "GroupShuffleSplit test_size=0.2 seed=0",
            "n_train": int(len(train_idx)),
            "n_test": int(len(test_idx)),
            "test_groups": sorted(str(g) for g in set(groups[test_idx])),
            "attribution_images": [paths[j] for j in chosen],
        },
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print("wrote", OUT)
    print(json.dumps({k: round(v["accuracy"], 4) for k, v in results.items() if "accuracy" in v},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
