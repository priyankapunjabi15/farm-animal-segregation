# prepare_dataset.py
# PURPOSE: Rename folders to English and split into train/val/test sets

import os
import shutil
import random
from pathlib import Path

# ─── CONFIGURATION ────────────────────────────────────────────────────────────
SOURCE_DIR   = r"C:\Users\Lenovo\Documents\PY\raw-img" # ← CHANGE THIS to your dataset path
OUTPUT_DIR   = r"C:\Users\Lenovo\Documents\PY\dataset"   # ← CHANGE THIS to where you want output
TRAIN_RATIO  = 0.70   # 70% for training
VAL_RATIO    = 0.15   # 15% for validation
TEST_RATIO   = 0.15   # 15% for testing
RANDOM_SEED  = 42
# ──────────────────────────────────────────────────────────────────────────────

# Maps Italian folder names → English class names
FOLDER_MAP = {
    "mucca":  "cow",
    "pecora": "sheep"
}

random.seed(RANDOM_SEED)

def split_and_copy(source_dir, output_dir, folder_map, train_r, val_r, test_r):
    """Reads images from source, renames classes, splits into train/val/test."""

    for italian_name, english_name in folder_map.items():
        src_class_dir = Path(source_dir) / italian_name
        if not src_class_dir.exists():
            print(f"[WARNING] Folder not found: {src_class_dir}")
            continue

        # Collect all image files
        images = [
            f for f in src_class_dir.iterdir()
            if f.suffix.lower() in [".jpg", ".jpeg", ".png", ".bmp"]
        ]
        random.shuffle(images)

        n = len(images)
        n_train = int(n * train_r)
        n_val   = int(n * val_r)
        # remainder goes to test
        splits = {
            "train": images[:n_train],
            "val":   images[n_train : n_train + n_val],
            "test":  images[n_train + n_val:]
        }

        for split_name, split_files in splits.items():
            dest = Path(output_dir) / split_name / english_name
            dest.mkdir(parents=True, exist_ok=True)
            for img_path in split_files:
                shutil.copy2(img_path, dest / img_path.name)
            print(f"  [{english_name}] {split_name:5s}: {len(split_files)} images → {dest}")

    print("\n Dataset preparation complete!")

split_and_copy(SOURCE_DIR, OUTPUT_DIR, FOLDER_MAP, TRAIN_RATIO, VAL_RATIO, TEST_RATIO)