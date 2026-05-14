"""YOLO-based human pose estimator.

Keypoint indices follow the COCO 17-keypoint layout.
"""

import logging

import numpy as np
from ultralytics import YOLO

log = logging.getLogger(__name__)

#: COCO keypoint indices used for deadlift analysis.
SHOULDER_L = 5
SHOULDER_R = 6
HIP_L = 11
HIP_R = 12
KNEE_L = 13
KNEE_R = 14


class PoseEstimator:
    """Estimate human body keypoints from a video frame.

    Args:
        model_path: Path to a YOLO pose ``.pt`` weights file.
        conf: Minimum detection confidence.
    """
    def __init__(self, model_path: str = "yolo11n-pose.pt", conf: float = 0.5):
        log.info("Loading pose model from %s", model_path)
        self._model = YOLO(model_path)
        self._conf = conf

    def estimate(self, frame: np.ndarray) -> np.ndarray | None:
        """Return keypoints for the first detected person, or ``None``."""
        try:
            results = self._model(frame, verbose=False)[0]
            if results.keypoints is None or len(results.keypoints.data) == 0:
                return None
            return results.keypoints.data[0].cpu().numpy()
        except Exception:
            log.warning("Pose estimation failed", exc_info=True)
            return None

    @staticmethod
    def get_keypoint(
        keypoints: np.ndarray, index: int, min_conf: float = 0.5
    ) -> np.ndarray | None:
        """Extract a single keypoint as ``(x, y)`` if above *min_conf*."""
        kp = keypoints[index]
        if kp[2] < min_conf:
            return None
        return kp[:2].astype(int)
