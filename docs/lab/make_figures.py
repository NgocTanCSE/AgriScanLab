#!/usr/bin/env python3
"""Regenerate the report figures in black and white (print friendly).

Every figure in docs/lab/figures is rebuilt here from measurements already on
disk, so the Word report has no colour except the sample photographs.

Inputs
------
research/outputs/metrics/holdout_eval.json      grouped / random / external
research/outputs/metrics/shortcut_experiments.json  probes, ECE, per-group
research/data/parity/predictions (via holdout run)

Run: python3 docs/lab/make_figures.py
"""
from __future__ import annotations

import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import cv2
import numpy as np
from matplotlib.patches import FancyBboxPatch

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FIG = os.path.join(ROOT, "docs", "lab", "figures")
METRICS = os.path.join(ROOT, "research", "outputs", "metrics")
HOLDOUT = os.path.join(METRICS, "holdout_eval.json")
SHORTCUT = os.path.join(METRICS, "shortcut_experiments.json")

INK = "#000000"
GREY = "#8C8C8C"
LIGHT = "#D9D9D9"
# three greys replace the old dark green / light green / tan
SHADES = ["#2B2B2B", "#8C8C8C", "#D0D0D0"]
HATCHES = ["", "//", ""]

plt.rcParams.update({
    "font.family": "DejaVu Serif",
    "font.size": 9,
    "axes.edgecolor": INK,
    "axes.labelcolor": INK,
    "text.color": INK,
    "xtick.color": INK,
    "ytick.color": INK,
    "axes.grid": False,
    "figure.facecolor": "white",
    "savefig.facecolor": "white",
})


def clean(ax, grid_axis=None):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    if grid_axis:
        ax.grid(axis=grid_axis, color=LIGHT, linewidth=0.6)
        ax.set_axisbelow(True)


def fig_accuracy_bar():
    m = json.load(open(HOLDOUT, encoding="utf-8"))
    models = [("HSV + logistic", "hsv_logreg_rice"), ("HOG + logistic", "hog_logreg_rice")]
    splits = [("Grouped 80/20 (trong miền)", "grouped_80_20"),
              ("Random 80/20 (rò rỉ)", "random_80_20"),
              ("Ngoài miền VN", "external_vn")]
    fig, ax = plt.subplots(figsize=(7.4, 3.6), dpi=200)
    width = 0.26
    xs = np.arange(len(models))
    for i, (label, key) in enumerate(splits):
        vals = [m[f"{name}::{key}"]["accuracy"] * 100 for _, name in models]
        bars = ax.bar(xs + (i - 1) * width, vals, width, label=label,
                      color=SHADES[i], edgecolor=INK, linewidth=0.7, hatch=HATCHES[i])
        for bar, v in zip(bars, vals):
            ax.text(bar.get_x() + bar.get_width() / 2, v + 1.2, f"{v:.1f}",
                    ha="center", va="bottom", fontsize=8)
    ax.axhline(100 / 3, color=INK, linestyle=":", linewidth=0.9)
    ax.text(-0.47, 100 / 3 + 1.5, "mức ngẫu nhiên 33,3%", ha="left", fontsize=7.5,
            style="italic", bbox=dict(facecolor="white", edgecolor="none", pad=1.0))
    ax.set_xticks(xs)
    ax.set_xticklabels([label for label, _ in models])
    ax.set_ylabel("Accuracy (%)")
    ax.set_ylim(0, 112)
    ax.set_yticks([0, 20, 40, 60, 80, 100])
    clean(ax, "y")
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.14))
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "accuracy_bar.png"), bbox_inches="tight")
    plt.close(fig)


def fig_probe_accuracy():
    s = json.load(open(SHORTCUT, encoding="utf-8"))
    order = [("full", "Ảnh đầy đủ (521)"),
             ("hist_only", "Chỉ histogram màu (512)"),
             ("border15", "Chỉ viền 15% khung (521)"),
             ("center50", "Crop giữa 50% (521)"),
             ("grid4", "Lưới màu 4×4 (96)")]
    names = [label for key, label in order if key in s["probes"]]
    vals = [s["probes"][key]["accuracy"] * 100 for key, _ in order if key in s["probes"]]
    ext = s["probes"]["external_hog"]["accuracy"] * 100
    fig, ax = plt.subplots(figsize=(7.4, 3.3), dpi=200)
    y = np.arange(len(names))
    bars = ax.barh(y, vals, 0.55, color=SHADES[1], edgecolor=INK, linewidth=0.7)
    bars[-1].set_hatch("//")
    for bar, v in zip(bars, vals):
        ax.text(v + 1.2, bar.get_y() + bar.get_height() / 2, f"{v:.2f}%",
                va="center", fontsize=8)
    ax.axvline(ext, color=INK, linestyle="--", linewidth=0.9)
    ax.text(ext + 1.2, len(names) - 0.35, f"HOG ngoài miền ({ext:.1f}%)", fontsize=7.5, style="italic")
    ax.set_yticks(y)
    ax.set_yticklabels(names)
    ax.set_xlim(0, 108)
    ax.set_xlabel("Accuracy grouped 80/20 (%)")
    clean(ax, "x")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "probe_accuracy.png"), bbox_inches="tight")
    plt.close(fig)


def fig_confusion():
    m = json.load(open(HOLDOUT, encoding="utf-8"))
    cm = np.asarray(m["hog_logreg_rice::grouped_80_20"]["confusion"])
    labels = ["Bạc lá", "Đạo ôn", "Đốm nâu", "Vàng lùn"]
    fig, ax = plt.subplots(figsize=(4.6, 4.0), dpi=200)
    im = ax.imshow(cm, cmap="Greys", vmin=0, vmax=cm.max())
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(j, i, str(cm[i, j]), ha="center", va="center", fontsize=9,
                    color="white" if cm[i, j] > cm.max() * 0.55 else INK)
    ax.set_xticks(range(4)); ax.set_yticks(range(4))
    ax.set_xticklabels(labels, rotation=35, ha="right")
    ax.set_yticklabels(labels)
    ax.set_xlabel("Dự đoán"); ax.set_ylabel("Nhãn thật")
    cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
    cb.outline.set_edgecolor(INK)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "confusion_hog_grouped.png"), bbox_inches="tight")
    plt.close(fig)


def fig_vn_recall():
    m = json.load(open(HOLDOUT, encoding="utf-8"))
    classes = ["bacterial_blight", "blast", "brown_spot"]
    vn = ["Bạc lá", "Đạo ôn", "Đốm nâu"]
    hsv = [m["hsv_logreg_rice::external_vn"]["per_class"][c]["recall"] * 100 for c in classes]
    hog = [m["hog_logreg_rice::external_vn"]["per_class"][c]["recall"] * 100 for c in classes]
    fig, ax = plt.subplots(figsize=(6.2, 3.2), dpi=200)
    xs = np.arange(len(vn))
    b1 = ax.bar(xs - 0.19, hsv, 0.38, label="HSV + logistic", color=SHADES[0], edgecolor=INK, linewidth=0.7)
    b2 = ax.bar(xs + 0.19, hog, 0.38, label="HOG + logistic", color=SHADES[2], edgecolor=INK, linewidth=0.7, hatch="//")
    for bars in (b1, b2):
        for bar in bars:
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.2,
                    f"{bar.get_height():.1f}", ha="center", va="bottom", fontsize=7.5)
    ax.set_xticks(xs); ax.set_xticklabels(vn)
    ax.set_ylabel("Recall (%)"); ax.set_ylim(0, 72)
    clean(ax, "y")
    ax.legend(frameon=False, fontsize=8, ncol=2, loc="upper right")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "vn_recall.png"), bbox_inches="tight")
    plt.close(fig)


def fig_pipeline():
    steps = [
        ("Ảnh lá\nđiện thoại", "một lá,\nnền vườn"),
        ("Trích đặc trưng", "HSV 521 chiều\nhoặc HOG 8.100 chiều"),
        ("Chuẩn hoá", "StandardScaler\n(theo tập train)"),
        ("Phân loại", "logistic / SVM\nsoftmax 4 lớp"),
        ("Đầu ra", "1 trong 4 bệnh\nkèm top-k xác suất"),
        ("Đánh giá", "grouped split,\nngoài miền, probe"),
    ]
    fig, ax = plt.subplots(figsize=(8.2, 1.95), dpi=200)
    ax.set_xlim(0, len(steps) * 2.1)
    ax.set_ylim(0, 2.0)
    ax.axis("off")
    for i, (title, sub) in enumerate(steps):
        x = i * 2.1 + 0.06
        box = FancyBboxPatch((x, 0.55), 1.78, 1.05, boxstyle="round,pad=0.02,rounding_size=0.08",
                             facecolor="white", edgecolor=INK, linewidth=0.9)
        ax.add_patch(box)
        ax.text(x + 0.89, 1.24, title, ha="center", va="center", fontsize=7.6, weight="bold")
        ax.text(x + 0.89, 0.86, sub, ha="center", va="center", fontsize=5.9, color="#333333")
        if i < len(steps) - 1:
            ax.annotate("", xy=(x + 2.02, 1.07), xytext=(x + 1.84, 1.07),
                        arrowprops=dict(arrowstyle="->", color=INK, linewidth=0.8))
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "pipeline.png"), bbox_inches="tight")
    plt.close(fig)


def fig_attribution():
    """Grayscale per-pixel contribution map for the linear HSV model.

    The logistic model is linear over histogram bins, so the contribution of a
    pixel is w[class, bin(pixel)] / sigma[bin(pixel)] exactly.
    """
    sys.path.insert(0, os.path.join(ROOT, "research", "scripts"))
    sys.path.insert(0, ROOT)
    import export_rust_models as ex
    from lab_ml.features import resize_bgr

    data_dir = os.path.join(ROOT, ".research_data", "benh_lua", "Rice Leaf Disease Images")
    folder_to_class = {"Bacterialblight": "bacterial_blight", "Blast": "blast",
                       "Brownspot": "brown_spot", "Tungro": "tungro"}
    model = ex.load_json_model(os.path.join(ROOT, "rust_lab", "models", "hsv_logreg_rice.json"))
    coef = np.asarray(model["coef"], dtype=np.float32)
    scale = np.maximum(np.asarray(model["scaler_scale"], dtype=np.float32), 1e-8)
    mean = np.asarray(model["scaler_mean"], dtype=np.float32)

    def attribution(img):
        small = resize_bgr(img, 128)
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        b = (np.minimum((hsv[:, :, 0].astype(np.int32) * 8) // 180, 7) * 64
             + np.minimum((hsv[:, :, 1].astype(np.int32) * 8) // 256, 7) * 8
             + np.minimum((hsv[:, :, 2].astype(np.int32) * 8) // 256, 7))
        hist = np.bincount(b.ravel(), minlength=512) / b.size
        z = (hist - mean[:512]) / scale[:512]
        pred = int(np.argmax(coef[:, :512] @ z + np.asarray(model["intercept"])))
        return pred, (coef[pred, :512] / scale[:512])[b]

    tiles = []
    for folder in sorted(folder_to_class):
        cls = folder_to_class[folder]
        d = os.path.join(data_dir, folder)
        picked = None
        for fn in sorted(os.listdir(d))[:60]:
            img = cv2.imread(os.path.join(d, fn), cv2.IMREAD_COLOR)
            if img is None:
                continue
            pred, attr = attribution(img)
            if pred != ex.CLASSES.index(cls):
                continue
            spread = float(np.percentile(attr, 99) - np.percentile(attr, 1))
            if picked is None or spread > picked[0]:
                picked = (spread, img, attr, pred)
        if picked is None:
            continue
        _, img, attr, pred = picked
        img = cv2.resize(img, (240, 240), interpolation=cv2.INTER_AREA)
        # The report prints in black and white, so the photo tile and the
        # overlay are both grayscale; contribution reads as brightness.
        img = cv2.cvtColor(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
        lo, hi = np.percentile(attr, 2), np.percentile(attr, 98)
        norm = np.clip((attr - lo) / (hi - lo + 1e-8), 0, 1)
        norm = cv2.resize(norm, (240, 240), interpolation=cv2.INTER_NEAREST)
        attr_gray = cv2.cvtColor((norm * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
        overlay = cv2.addWeighted(img, 0.28, attr_gray, 0.72, 0)
        label = ex.DISPLAY_LABELS[ex.CLASSES[pred]]
        pair = []
        for tile in (img, overlay):
            pair.append(_draw_label(tile, label))
        tiles.append(np.hstack(pair))

    # Two pairs per row: four pairs stacked would be 31 cm tall at print width
    # and would overflow the page, so the grid is 2 x 4 tiles instead of 4 x 2.
    rows = []
    for i in range(0, len(tiles), 2):
        rows.append(np.hstack(tiles[i:i + 2]))
    cv2.imwrite(os.path.join(FIG, "attribution.png"), np.vstack(rows))


def _draw_label(tile, label):
    """cv2.putText has no Unicode coverage, so labels are drawn with PIL."""
    from PIL import Image, ImageDraw, ImageFont

    rgb = cv2.cvtColor(tile, cv2.COLOR_BGR2RGB)
    pil = Image.fromarray(rgb)
    draw = ImageDraw.Draw(pil)
    font_path = None
    for candidate in ("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
                      "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"):
        if os.path.isfile(candidate):
            font_path = candidate
            break
    font = ImageFont.truetype(font_path, 15) if font_path else ImageFont.load_default()
    x, y = 8, 216
    for dx, dy in ((0, 1), (1, 0), (1, 1)):
        draw.text((x + dx, y + dy), label, font=font, fill=(0, 0, 0))
    draw.text((x, y), label, font=font, fill=(255, 255, 255))
    return cv2.cvtColor(np.asarray(pil), cv2.COLOR_RGB2BGR)


def main():
    os.makedirs(FIG, exist_ok=True)
    fig_pipeline()
    fig_accuracy_bar()
    fig_confusion()
    fig_vn_recall()
    fig_probe_accuracy()
    fig_attribution()
    print("figures written to", FIG)


if __name__ == "__main__":
    main()
