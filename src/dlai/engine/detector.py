"""YOLO-based barbell and weight-plate detector."""

import logging
from pathlib import Path

import numpy as np
from ultralytics import YOLO

log = logging.getLogger(__name__)


class BarbellDetector:
    """Detect barbell equipment in video frames.

    Uses a fine-tuned YOLO model trained to recognise two classes:
    *Weight* (plates) and *Rod* (barbell bar).

    Args:
        model_path: Path to a ``.pt`` YOLO weights file.
        conf: Minimum detection confidence threshold.
    """
    CLASS_WEIGHT = "Weight"
    CLASS_ROD = "Rod"

    def __init__(self, model_path: str, conf: float = 0.45):
        path = Path(model_path)
        if not path.exists():
            raise FileNotFoundError(
                f"Detector model not found: {path.resolve()}. "
                "Place a trained YOLO model at this path or update the config."
            )
        log.info("Loading detector model from %s", path)
        self._model = YOLO(str(path))
        self._conf = conf

    def detect(self, frame: np.ndarray) -> list[dict]:
        """Run inference on *frame* and return a list of detection dicts.

        Each dict contains ``label``, ``bbox`` (x1, y1, x2, y2),
        ``center`` (cx, cy), and ``confidence``.
        """
        results = self._model(frame, verbose=False, conf=self._conf)[0]
        detections = []
        for box in results.boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            detections.append(
                {
                    "label": results.names[int(box.cls[0])],
                    "bbox": (x1, y1, x2, y2),
                    "center": ((x1 + x2) // 2, (y1 + y2) // 2),
                    "confidence": float(box.conf[0]),
                }
            )
        return detections

    def find_weight(self, detections: list[dict]) -> dict | None:
        """Return the first *Weight* detection, or ``None``."""
        for d in detections:
            if d["label"] == self.CLASS_WEIGHT:
                return d
        return None
