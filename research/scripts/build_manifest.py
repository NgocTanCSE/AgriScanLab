#!/usr/bin/env python3
"""Build a manifest CSV from a class-folder dataset.

Expected layout:
    <data-dir>/<class folder>/<image files>

The manifest is the single source of truth for every experiment:
    image_id, path, label, crop, source, group_id, sha256, width, height

`group_id` is the original capture prefix (BLAST1_001.jpg -> BLAST1) or the
folder name when no numeric suffix exists.  For local captures, use
orchard_id as group_id instead.

Examples:
    python research/scripts/build_manifest.py \
        --data-dir ".research_data/benh_lua/Rice Leaf Disease Images" \
        --source rice_leaf --crop rice \
        --out research/data/manifests/rice_leaf.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
from collections import Counter

import cv2

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

DEFAULT_CLASS_MAP = {
    "Bacterialblight": "bacterial_blight",
    "Blast": "blast",
    "Brownspot": "brown_spot",
    "Tungro": "tungro",
    "Normal": "healthy",
    "Healthy": "healthy",
    "01": "brown_spot",
    "02": "blast",
    "03": "bacterial_blight",
    "04": "healthy",
}
EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def slug(s: str) -> str:
    s = s.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    return s.strip("_") or "unknown"


def group_of(filename: str) -> str:
    base = os.path.splitext(os.path.basename(filename))[0]
    m = re.match(r"^(.*?)[_-]?\d+$", base)
    return m.group(1) if m else base


def image_size(path: str):
    img = cv2.imread(path, cv2.IMREAD_COLOR)
    if img is None:
        return None
    h, w = img.shape[:2]
    return w, h


def build(data_dir: str, source: str, crop: str, out_path: str, class_map: dict):
    rows = []
    for folder in sorted(os.listdir(data_dir)):
        d = os.path.join(data_dir, folder)
        if not os.path.isdir(d):
            continue
        label = class_map.get(folder) or DEFAULT_CLASS_MAP.get(folder) or slug(folder)
        for fn in sorted(os.listdir(d)):
            ext = os.path.splitext(fn)[1].lower()
            if ext not in EXTS:
                continue
            p = os.path.join(d, fn)
            rel = os.path.relpath(p, REPO_ROOT)
            size = image_size(p)
            if size is None:
                print(f"[skip] unreadable: {p}", file=sys.stderr)
                continue
            w, h = size
            sha = hashlib.sha256(open(p, "rb").read()).hexdigest()
            image_id = f"{source}_{hashlib.sha1(rel.encode()).hexdigest()[:12]}"
            rows.append({
                "image_id": image_id,
                "path": rel,
                "label": label,
                "crop": crop,
                "source": source,
                "group_id": group_of(fn),
                "sha256": sha,
                "width": w,
                "height": h,
            })

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else [
            "image_id", "path", "label", "crop", "source", "group_id",
            "sha256", "width", "height",
        ])
        writer.writeheader()
        writer.writerows(rows)

    print(f"wrote {out_path}: {len(rows)} images")
    print("  labels:", dict(Counter(r["label"] for r in rows)))
    print("  groups:", len(set(r["group_id"] for r in rows)))
    dup = len(rows) - len(set(r["sha256"] for r in rows))
    print(f"  exact duplicate hashes: {dup}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--source", required=True)
    ap.add_argument("--crop", default="rice")
    ap.add_argument("--out", required=True)
    ap.add_argument("--class-map", default="{}", help="JSON mapping folder -> label")
    args = ap.parse_args()
    try:
        class_map = json.loads(args.class_map)
    except Exception as exc:
        raise SystemExit(f"invalid --class-map JSON: {exc}")
    build(args.data_dir, args.source, args.crop, args.out, class_map)


if __name__ == "__main__":
    main()
