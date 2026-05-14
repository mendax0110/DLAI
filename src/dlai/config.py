"""Application configuration models.

All configuration is defined as Pydantic models with sensible defaults.
Values can be overridden programmatically when constructing
:class:`AppConfig`.
"""

from pathlib import Path

from pydantic import BaseModel


class CameraConfig(BaseModel):
    """Camera capture settings.

    Attributes:
        index: System camera index (0 = default camera).
        width: Requested frame width in pixels.
        height: Requested frame height in pixels.
        fps: Requested frames-per-second.
    """

    index: int = 0
    width: int = 1280
    height: int = 720
    fps: int = 30


class ModelConfig(BaseModel):
    """Paths and confidence thresholds for YOLO models.

    Attributes:
        detector_path: Path to the trained object-detection model.
        pose_path: Path to the pose-estimation model.
        detector_conf: Minimum confidence for detection results.
        pose_conf: Minimum confidence for pose keypoints.
    """

    detector_path: str = "models/best.pt"
    pose_path: str = "yolo11n-pose.pt"
    detector_conf: float = 0.45
    pose_conf: float = 0.5


class AnalysisConfig(BaseModel):
    """Thresholds that govern lift-phase detection and form evaluation.

    Attributes:
        lift_threshold_px: Vertical displacement (px) to trigger lift start.
        drop_threshold_px: Vertical displacement (px) to count a completed rep.
        unstable_velocity: Velocity below which a warning is issued.
        setup_displacement_px: Displacement (px) distinguishing setup from ascent.
        lockout_angle: Hip angle (degrees) considered full lockout.
        high_hip_angle: Hip angle above which "hips too high" is flagged.
        squat_angle: Hip angle below which "squatting" is flagged.
    """

    lift_threshold_px: int = 40
    drop_threshold_px: int = 35
    unstable_velocity: float = -50.0
    setup_displacement_px: int = 80
    lockout_angle: float = 175.0
    high_hip_angle: float = 100.0
    squat_angle: float = 45.0


class AppConfig(BaseModel):
    """Top-level application configuration.

    Attributes:
        camera: Camera capture settings.
        model: Model paths and confidence thresholds.
        analysis: Lift analysis thresholds.
        host: Server bind address.
        port: Server port.
        static_dir: Path to the built frontend assets.
    """

    camera: CameraConfig = CameraConfig()
    model: ModelConfig = ModelConfig()
    analysis: AnalysisConfig = AnalysisConfig()
    host: str = "0.0.0.0"
    port: int = 8000
    static_dir: Path = Path(__file__).resolve().parent.parent.parent / "web" / "dist"
