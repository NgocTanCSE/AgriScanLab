#!/usr/bin/env python3
"""Create honest train/test splits from a manifest.

Splits produced:
  random.json        stratified random 80/20 (leakage comparison only)
  grouped.json       grouped 80/20 by group_id (unseen capture group)
  group_kfold.json   5-fold GroupKFold (mean ± std, not a single split)
  domain.json        leave-one-source-out (only when >1 source)

The grouped split tries seeds until every class appears in both train and test.
If that is impossible (too few groups per class), it picks the seed with the
best class coverage and records the limitation in the JSON.

Example:
    python research/scripts/make_splits.py \
        --manifest research/data/manifests/rice_leaf.csv \
        --out-dir research/data/splits \
        --group-key group_id
"""
from __future__ import annotations

import argparse
import csv
import json
import os
from collections import Counter, defaultdict

import numpy as np
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, StratifiedShuffleSplit


def load_manifest(path: str):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise SystemExit("empty manifest")
    return rows


def coverage(rows, idx):
    return sorted(set(rows[i]["label"] for i in idx))


def class_counts(rows, idx):
    return dict(Counter(rows[i]["label"] for i in idx))


def choose_grouped(rows, y, groups, test_size: float):
    labels = set(y)
    best = None
    for seed in range(200):
        gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
        tr, te = next(gss.split(np.zeros(len(y)), y, groups))
        tr_labels, te_labels = set(y[i] for i in tr), set(y[i] for i in te)
        score = (len(tr_labels & labels) + len(te_labels & labels), len(te_labels))
        if best is None or score > best[0]:
            best = (score, seed, tr, te)
        if tr_labels == labels and te_labels == labels:
            return seed, tr, te, True
    _, seed, tr, te = best
    return seed, tr, te, False


def write_json(out_dir, name, payload):
    path = os.path.join(out_dir, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path


def write_csv(out_dir, name, rows, train_idx, test_idx):
    path = os.path.join(out_dir, name)
    tr, te = set(train_idx), set(test_idx)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["image_id", "split", "label", "group_id", "path"])
        for i, r in enumerate(rows):
            split = "train" if i in tr else ("test" if i in te else "")
            w.writerow([r["image_id"], split, r["label"], r.get("group_id", ""), r["path"]])
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out-dir", default="research/data/splits")
    ap.add_argument("--group-key", default="group_id")
    ap.add_argument("--test-size", type=float, default=0.2)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--n-splits", type=int, default=5)
    args = ap.parse_args()

    rows = load_manifest(args.manifest)
    labels = [r["label"] for r in rows]
    groups = [r.get(args.group_key) or r.get("group_id") or "unknown" for r in rows]
    y = np.asarray([sorted(set(labels)).index(l) for l in labels])
    group_arr = np.asarray(groups)
    os.makedirs(args.out_dir, exist_ok=True)
    label_names = sorted(set(labels))

    print(f"manifest: {len(rows)} images, {len(label_names)} classes, {len(set(groups))} groups")

    # 1) random stratified
    sss = StratifiedShuffleSplit(n_splits=1, test_size=args.test_size, random_state=args.seed)
    tr, te = next(sss.split(np.zeros(len(y)), y))
    write_json(args.out_dir, "random.json", {
        "kind": "random",
        "seed": args.seed,
        "test_size": args.test_size,
        "train": [rows[i]["image_id"] for i in tr],
        "test": [rows[i]["image_id"] for i in te],
        "n_train": len(tr), "n_test": len(te),
        "train_labels": coverage(rows, tr),
        "test_labels": coverage(rows, te),
        "train_class_counts": class_counts(rows, tr),
        "test_class_counts": class_counts(rows, te),
        "note": "Leakage comparison only: augmented copies of the same capture can appear in both sides.",
    })
    write_csv(args.out_dir, "random.csv", rows, tr, te)
    print("  random: test", len(te), class_counts(rows, te))

    # 2) grouped 80/20
    seed, tr, te, all_classes = choose_grouped(rows, y, group_arr, args.test_size)
    write_json(args.out_dir, "grouped.json", {
        "kind": "grouped",
        "seed": seed,
        "test_size": args.test_size,
        "group_key": args.group_key,
        "train": [rows[i]["image_id"] for i in tr],
        "test": [rows[i]["image_id"] for i in te],
        "n_train": len(tr), "n_test": len(te),
        "train_groups": sorted(set(groups[i] for i in tr)),
        "test_groups": sorted(set(groups[i] for i in te)),
        "train_labels": coverage(rows, tr),
        "test_labels": coverage(rows, te),
        "train_class_counts": class_counts(rows, tr),
        "test_class_counts": class_counts(rows, te),
        "all_classes_in_both_sides": all_classes,
        "note": "Main split: test groups are unseen. Random split is not used as the main score.",
    })
    write_csv(args.out_dir, "grouped.csv", rows, tr, te)
    print("  grouped: seed", seed, "test", len(te), class_counts(rows, te),
          "all_classes", all_classes)

    # 3) GroupKFold
    gkf = GroupKFold(n_splits=args.n_splits)
    folds = []
    for k, (tr, te) in enumerate(gkf.split(np.zeros(len(y)), y, group_arr)):
        folds.append({
            "fold": k,
            "train": [rows[i]["image_id"] for i in tr],
            "test": [rows[i]["image_id"] for i in te],
            "n_train": len(tr), "n_test": len(te),
            "test_groups": sorted(set(groups[i] for i in te)),
            "test_labels": coverage(rows, te),
            "test_class_counts": class_counts(rows, te),
        })
        print(f"  fold {k}: test {len(te)} groups={len(set(groups[i] for i in te))} "
              f"labels={len(set(labels[i] for i in te))}")
    write_json(args.out_dir, "group_kfold.json", {
        "kind": "group_kfold",
        "n_splits": args.n_splits,
        "group_key": args.group_key,
        "folds": folds,
        "note": "Report mean ± std across folds; some folds may lack a rare class.",
    })

    # 4) leave-one-source-out
    sources = sorted(set(r.get("source", "") for r in rows))
    if len(sources) > 1:
        domain = []
        for src in sources:
            tr = [i for i, r in enumerate(rows) if r.get("source") != src]
            te = [i for i, r in enumerate(rows) if r.get("source") == src]
            domain.append({
                "held_out_source": src,
                "train": [rows[i]["image_id"] for i in tr],
                "test": [rows[i]["image_id"] for i in te],
                "n_train": len(tr), "n_test": len(te),
                "test_labels": coverage(rows, te),
                "test_class_counts": class_counts(rows, te),
            })
            print(f"  domain {src}: test {len(te)}")
        write_json(args.out_dir, "domain.json", {
            "kind": "leave_one_source_out",
            "sources": sources,
            "folds": domain,
        })
    else:
        print("  domain: skipped (only one source)")

    print(f"\nwrote splits to {args.out_dir}")


if __name__ == "__main__":
    main()
