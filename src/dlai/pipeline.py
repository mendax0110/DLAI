"""Real-time analysis pipeline combining detection, pose, and tracking."""

import logging

import cv2
import numpy as np

from .config import AppConfig
from .engine.analyzer import (
    FormFeedback,
    FormSeverity,
    LiftPhase,
    compute_angle,
    evaluate_form,
)
from .engine.detector import BarbellDetector
from .engine.pose import HIP_L, KNEE_L, SHOULDER_L, PoseEstimator
from .engine.tracker import RepTracker

log = logging.getLogger(__name__)

_SEVERITY_COLORS = {
    FormSeverity.GOOD: (0, 255, 0),
    FormSeverity.WARNING: (0, 165, 255),
    FormSeverity.DANGER: (0, 0, 255),
}


class FrameResult:
    """Container for a processed frame and its associated metrics."""

    __slots__ = ("annotated_frame", "metrics")

    def __init__(self):
        self.annotated_frame: np.ndarray | None = None
        self.metrics: dict = {}


class Pipeline:
    """Orchestrate detector, pose estimator, and rep tracker.

    Accepts raw video frames and returns annotated frames with an
    on-screen HUD plus a metrics dictionary for the frontend.

    Args:
        config: Application configuration.
    """

    def __init__(self, config: AppConfig):
        self._config = config
        try:
            self._detector = BarbellDetector(config.model.detector_path, config.model.detector_conf)
        except FileNotFoundError:
            log.error("Detector model not found at '%s'", config.model.detector_path)
            raise
        try:
            self._pose = PoseEstimator(config.model.pose_path, config.model.pose_conf)
        except Exception:
            log.error("Failed to load pose model from '%s'", config.model.pose_path)
            raise
        self._tracker = RepTracker(
            config.analysis.lift_threshold_px,
            config.analysis.drop_threshold_px,
        )
        self._frame_index = 0

    def reset(self) -> None:
        self._tracker.reset()
        self._frame_index = 0

    def process_frame(self, frame: np.ndarray, fps: float) -> FrameResult:
        """Process a single video frame through the full pipeline.

        Returns a :class:`FrameResult` with the annotated image and
        a metrics dict suitable for JSON serialization.
        """
        result = FrameResult()
        annotated = frame.copy()
        self._frame_index += 1
        cfg = self._config.analysis

        # -- Object detection --
        try:
            detections = self._detector.detect(frame)
        except Exception:
            log.warning("Detection failed on frame %d", self._frame_index, exc_info=True)
            detections = []
        weight = self._detector.find_weight(detections)

        for det in detections:
            x1, y1, x2, y2 = det["bbox"]
            cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(
                annotated,
                f'{det["label"]} {det["confidence"]:.2f}',
                (x1, y1 - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 255, 0),
                2,
            )

        weight_cy = float(weight["center"][1]) if weight else None
        self._tracker.update(weight_cy, self._frame_index, fps)

        # -- Pose estimation --
        keypoints = self._pose.estimate(frame)
        hip_angle = 0.0
        phase = LiftPhase.IDLE
        feedback = FormFeedback("NO POSE", FormSeverity.WARNING)

        if keypoints is not None:
            shoulder = PoseEstimator.get_keypoint(keypoints, SHOULDER_L)
            hip = PoseEstimator.get_keypoint(keypoints, HIP_L)
            knee = PoseEstimator.get_keypoint(keypoints, KNEE_L)

            if shoulder is not None and hip is not None and knee is not None:
                hip_angle = compute_angle(
                    shoulder.astype(float), hip.astype(float), knee.astype(float)
                )
                phase, feedback = evaluate_form(
                    hip_angle,
                    self._tracker.state.current_displacement,
                    self._tracker.state.is_lifting,
                    cfg.setup_displacement_px,
                    cfg.lockout_angle,
                    cfg.high_hip_angle,
                    cfg.squat_angle,
                )

                cv2.line(annotated, tuple(shoulder), tuple(hip), (255, 255, 0), 3)
                cv2.line(annotated, tuple(hip), tuple(knee), (255, 255, 0), 3)
                for pt in (shoulder, hip, knee):
                    cv2.circle(annotated, tuple(pt), 5, (255, 0, 0), -1)
                cv2.putText(
                    annotated,
                    f"{hip_angle:.1f} deg",
                    (int(hip[0]) + 10, int(hip[1])),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 255),
                    2,
                )

        # -- HUD overlay --
        state = self._tracker.state
        overlay = annotated.copy()
        cv2.rectangle(overlay, (10, 10), (320, 210), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.7, annotated, 0.3, 0, annotated)

        hud_lines = [
            (f"Reps: {state.rep_count}", (255, 255, 255)),
            (f"Time: {state.live_rep_time:.2f}s", (0, 255, 255)),
            (f"Avg: {state.avg_rep_time:.2f}s", (255, 255, 255)),
            (f"Peak Vel: {state.peak_velocity:.1f}", (255, 255, 255)),
            (f"Hip Angle: {hip_angle:.1f}", (0, 255, 0)),
            (f"{feedback.message}", _SEVERITY_COLORS[feedback.severity]),
        ]
        y_off = 40
        for text, color in hud_lines:
            cv2.putText(annotated, text, (25, y_off), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 1)
            y_off += 30

        result.annotated_frame = annotated
        result.metrics = {
            "rep_count": state.rep_count,
            "live_time": round(state.live_rep_time, 2),
            "avg_time": round(state.avg_rep_time, 2),
            "peak_velocity": round(state.peak_velocity, 1),
            "hip_angle": round(hip_angle, 1),
            "displacement": round(state.current_displacement, 1),
            "velocity": round(state.current_velocity, 1),
            "phase": phase.value,
            "form_message": feedback.message,
            "form_severity": feedback.severity.value,
            "is_lifting": state.is_lifting,
            "timestamp": round(self._frame_index / fps, 3),
        }
        return result
