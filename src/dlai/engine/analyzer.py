"""Lift-phase classification and form evaluation.

Contains the core biomechanical logic that maps joint angles and bar
displacement to real-time coaching feedback.
"""

from enum import Enum

import numpy as np


class LiftPhase(str, Enum):
    """Discrete phases of a deadlift repetition."""
    IDLE = "idle"
    SETUP = "setup"
    ASCENT = "ascent"
    LOCKOUT = "lockout"


class FormSeverity(str, Enum):
    """Traffic-light severity for form feedback."""

    GOOD = "good"
    WARNING = "warning"
    DANGER = "danger"


class FormFeedback:
    """A short coaching message paired with a :class:`FormSeverity` level."""

    __slots__ = ("message", "severity")

    def __init__(self, message: str, severity: FormSeverity):
        self.message = message
        self.severity = severity


def compute_angle(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
    """Return the angle in degrees at vertex *b* formed by points *a-b-c*."""
    ba = a - b
    bc = c - b
    cos_angle = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-8)
    return float(np.degrees(np.arccos(np.clip(cos_angle, -1.0, 1.0))))


def evaluate_form(
    hip_angle: float,
    displacement: float,
    is_lifting: bool,
    setup_threshold: int = 80,
    lockout_angle: float = 175.0,
    high_hip_angle: float = 100.0,
    squat_angle: float = 45.0,
) -> tuple[LiftPhase, FormFeedback]:
    """Classify the current lift phase and generate form feedback.

    Args:
        hip_angle: Current hip joint angle in degrees.
        displacement: Vertical bar displacement in pixels from floor.
        is_lifting: Whether the bar is currently moving upward.
        setup_threshold: Displacement below which the lifter is in setup.
        lockout_angle: Hip angle considered full lockout.
        high_hip_angle: Angle above which hips are flagged too high.
        squat_angle: Angle below which the lifter is squatting.

    Returns:
        A ``(phase, feedback)`` tuple.
    """
    if not is_lifting:
        return LiftPhase.IDLE, FormFeedback("IDLE", FormSeverity.GOOD)

    if displacement < setup_threshold:
        phase = LiftPhase.SETUP
        if hip_angle > high_hip_angle:
            feedback = FormFeedback("HIPS TOO HIGH", FormSeverity.DANGER)
        elif hip_angle < squat_angle:
            feedback = FormFeedback("SQUATTING", FormSeverity.WARNING)
        else:
            feedback = FormFeedback("GOOD SETUP", FormSeverity.GOOD)
    else:
        if hip_angle > lockout_angle:
            phase = LiftPhase.LOCKOUT
            feedback = FormFeedback("LOCKOUT", FormSeverity.GOOD)
        else:
            phase = LiftPhase.ASCENT
            feedback = FormFeedback("DRIVING UP", FormSeverity.GOOD)

    return phase, feedback
