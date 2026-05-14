import logging
import os
import shutil
import threading
import uuid
from pathlib import Path
from typing import Callable

import cv2
import numpy as np
import torch
from ultralytics import YOLO

log = logging.getLogger(__name__)

DATA_DIR = Path("data")
IMAGES_DIR = DATA_DIR / "images"
LABELS_DIR = DATA_DIR / "labels"
MODELS_DIR = Path("models")

CLASS_NAMES = ["Weight", "Rod"]

# Global cancel event for stopping training
_cancel_event = threading.Event()


def cancel_training() -> None:
    """Signal the training loop to stop after the current epoch."""
    _cancel_event.set()
    log.info("Training cancellation requested")


def _ensure_dirs() -> None:
    for d in (IMAGES_DIR / "train", IMAGES_DIR / "val", LABELS_DIR / "train", LABELS_DIR / "val"):
        d.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)


def detect_device() -> str:
    """Return the best available device for training."""
    if torch.cuda.is_available():
        name = torch.cuda.get_device_name(0)
        log.info("CUDA GPU detected: %s", name)
        return "0"
    log.info("No CUDA GPU found, using CPU")
    return "cpu"


def save_frame(frame: np.ndarray) -> str:
    """Save a captured frame and return its ID."""
    _ensure_dirs()
    frame_id = uuid.uuid4().hex[:12]
    path = IMAGES_DIR / "train" / f"{frame_id}.jpg"
    cv2.imwrite(str(path), frame)
    log.info("Saved frame %s", path)
    return frame_id


def save_annotations(frame_id: str, annotations: list[dict]) -> None:
    """Save YOLO-format annotations for a frame.

    Each annotation: {"class_id": int, "x_center": float, "y_center": float,
                      "width": float, "height": float}  (all normalized 0-1)
    """
    _ensure_dirs()
    label_path = LABELS_DIR / "train" / f"{frame_id}.txt"
    lines = []
    for ann in annotations:
        cls = int(ann["class_id"])
        xc = float(ann["x_center"])
        yc = float(ann["y_center"])
        w = float(ann["width"])
        h = float(ann["height"])
        lines.append(f"{cls} {xc:.6f} {yc:.6f} {w:.6f} {h:.6f}")
    label_path.write_text("\n".join(lines) + "\n" if lines else "")
    log.info("Saved %d annotations for frame %s", len(annotations), frame_id)


def _sync_val_split() -> None:
    """Ensure val set has ~20% of labeled images with their labels."""
    # Clear stale val data and caches
    for f in (IMAGES_DIR / "val").glob("*"):
        f.unlink()
    for f in (LABELS_DIR / "val").glob("*"):
        f.unlink()
    for cache in LABELS_DIR.glob("*.cache"):
        cache.unlink()

    # Only use images that have labels
    labeled_images = []
    for img in sorted((IMAGES_DIR / "train").glob("*.jpg")):
        label = LABELS_DIR / "train" / img.with_suffix(".txt").name
        if label.exists() and label.read_text().strip():
            labeled_images.append(img)

    n_val = max(1, len(labeled_images) // 5)
    for img in labeled_images[:n_val]:
        shutil.copy2(img, IMAGES_DIR / "val" / img.name)
        src_label = LABELS_DIR / "train" / img.with_suffix(".txt").name
        shutil.copy2(src_label, LABELS_DIR / "val" / src_label.name)

    log.info("Val split: %d images (from %d labeled)", n_val, len(labeled_images))


def _create_dataset_yaml() -> Path:
    """Generate a YOLO dataset.yaml pointing to the data directory."""
    _ensure_dirs()
    _sync_val_split()

    yaml_path = DATA_DIR / "dataset.yaml"
    yaml_content = (
        f"path: {DATA_DIR.resolve()}\n"
        f"train: images/train\n"
        f"val: images/val\n"
        f"nc: {len(CLASS_NAMES)}\n"
        f"names: {CLASS_NAMES}\n"
    )
    yaml_path.write_text(yaml_content)
    log.info("Created dataset config at %s", yaml_path)
    return yaml_path


def get_dataset_stats() -> dict:
    """Return counts of images and annotations."""
    _ensure_dirs()
    train_images = list((IMAGES_DIR / "train").glob("*.jpg"))
    train_labels = list((LABELS_DIR / "train").glob("*.txt"))
    labeled = sum(1 for lf in train_labels if lf.read_text().strip())
    device = detect_device()
    return {
        "total_frames": len(train_images),
        "labeled_frames": labeled,
        "unlabeled_frames": len(train_images) - labeled,
        "device": "GPU" if device != "cpu" else "CPU",
    }


def train_model(
    epochs: int = 50,
    base_model: str = "yolo11n.pt",
    img_size: int = 640,
    patience: int = 15,
    batch: int = -1,
    freeze: int = 10,
    progress_callback: Callable[[dict], None] | None = None,
) -> str:
    """Train a YOLO model on collected data. Returns the path to the best model.

    Key parameters for speed & quality:
    - patience: early stopping epochs (stop if no improvement)
    - batch: -1 for auto batch size (fills GPU memory optimally)
    - freeze: freeze first N layers for transfer learning (crucial for small datasets)
    """
    _cancel_event.clear()

    yaml_path = _create_dataset_yaml()

    stats = get_dataset_stats()
    if stats["labeled_frames"] < 2:
        raise ValueError(
            f"Need at least 2 labeled frames to train, have {stats['labeled_frames']}"
        )

    device = detect_device()

    # For very small datasets, reduce freeze layers and epochs
    n_labeled = stats["labeled_frames"]
    effective_freeze = min(freeze, 10) if n_labeled < 20 else freeze

    log.info(
        "Starting training: %d labeled frames, %d epochs, base=%s, device=%s, "
        "patience=%d, batch=%s, freeze=%d",
        n_labeled, epochs, base_model, device, patience, batch, effective_freeze,
    )

    model = YOLO(base_model)

    # Register callback to check for cancellation after each epoch
    def _on_epoch_end(trainer):
        if _cancel_event.is_set():
            log.info("Training cancelled by user after epoch %d", trainer.epoch + 1)
            raise KeyboardInterrupt("Training cancelled by user")

    model.add_callback("on_train_epoch_end", _on_epoch_end)

    # Auto-determine workers (0 on Windows for stability, 4 otherwise)
    workers = 0 if os.name == "nt" else 4

    model.train(
        data=str(yaml_path),
        epochs=epochs,
        imgsz=img_size,
        device=device,
        project=str(MODELS_DIR),
        name="dlai_train",
        exist_ok=True,
        verbose=True,
        # --- Speed optimizations ---
        batch=batch,          # -1 = auto batch size (fills GPU memory)
        workers=workers,
        amp=True,             # mixed precision (2x faster on GPU)
        cache=True,           # cache images in RAM (fast for small datasets)
        # --- Quality optimizations ---
        patience=patience,    # early stopping
        freeze=effective_freeze,  # freeze backbone for transfer learning
        optimizer="AdamW",    # better convergence than SGD for small datasets
        cos_lr=True,          # cosine annealing LR schedule
        lr0=0.001,            # lower initial LR for fine-tuning
        lrf=0.01,             # final LR factor
        close_mosaic=10,      # disable mosaic augmentation for last 10 epochs
        pretrained=True,
        # --- Augmentation (tuned for small datasets) ---
        hsv_h=0.015,
        hsv_s=0.7,
        hsv_v=0.4,
        degrees=5.0,
        translate=0.1,
        scale=0.5,
        fliplr=0.5,
        mosaic=1.0,
        mixup=0.1,
    )

    # Copy best model to the expected location
    best_src = MODELS_DIR / "dlai_train" / "weights" / "best.pt"
    best_dst = MODELS_DIR / "best.pt"
    if best_src.exists():
        shutil.copy2(best_src, best_dst)
        log.info("Trained model saved to %s", best_dst)
        return str(best_dst)
    else:
        log.warning("best.pt not found after training at %s", best_src)
        return str(best_src)
