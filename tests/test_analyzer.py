import numpy as np

from dlai.engine.analyzer import (
    FormSeverity,
    LiftPhase,
    compute_angle,
    evaluate_form,
)
from dlai.engine.tracker import RepTracker


def test_compute_angle_straight():
    a = np.array([0.0, 0.0])
    b = np.array([1.0, 0.0])
    c = np.array([2.0, 0.0])
    assert abs(compute_angle(a, b, c) - 180.0) < 0.1


def test_compute_angle_right():
    a = np.array([0.0, 1.0])
    b = np.array([0.0, 0.0])
    c = np.array([1.0, 0.0])
    assert abs(compute_angle(a, b, c) - 90.0) < 0.1


def test_compute_angle_acute():
    a = np.array([1.0, 1.0])
    b = np.array([0.0, 0.0])
    c = np.array([1.0, 0.0])
    assert abs(compute_angle(a, b, c) - 45.0) < 0.1


def test_evaluate_form_idle():
    phase, fb = evaluate_form(90.0, 0.0, False)
    assert phase == LiftPhase.IDLE


def test_evaluate_form_setup_good():
    phase, fb = evaluate_form(70.0, 50.0, True)
    assert phase == LiftPhase.SETUP
    assert fb.severity == FormSeverity.GOOD
    assert fb.message == "GOOD SETUP"


def test_evaluate_form_hips_too_high():
    phase, fb = evaluate_form(120.0, 50.0, True)
    assert phase == LiftPhase.SETUP
    assert fb.severity == FormSeverity.DANGER
    assert fb.message == "HIPS TOO HIGH"


def test_evaluate_form_squatting():
    phase, fb = evaluate_form(30.0, 50.0, True)
    assert phase == LiftPhase.SETUP
    assert fb.severity == FormSeverity.WARNING


def test_evaluate_form_ascent():
    phase, fb = evaluate_form(120.0, 150.0, True)
    assert phase == LiftPhase.ASCENT
    assert fb.message == "DRIVING UP"


def test_evaluate_form_lockout():
    phase, fb = evaluate_form(178.0, 200.0, True)
    assert phase == LiftPhase.LOCKOUT


def test_tracker_rep_count():
    tracker = RepTracker(lift_threshold=40, drop_threshold=35)
    fps = 30.0

    # Bar at rest (floor calibration)
    for i in range(1, 11):
        tracker.update(500.0, i, fps)
    assert tracker.state.floor_y == 500.0
    assert tracker.state.rep_count == 0

    # Bar rises above threshold (500 - 41 = 459)
    for i in range(11, 21):
        tracker.update(450.0, i, fps)
    assert tracker.state.is_lifting

    # Bar returns to floor
    for i in range(21, 31):
        tracker.update(500.0, i, fps)
    assert not tracker.state.is_lifting
    assert tracker.state.rep_count == 1


def test_tracker_reset():
    tracker = RepTracker()
    tracker.update(500.0, 1, 30.0)
    tracker.update(400.0, 2, 30.0)
    tracker.reset()
    assert tracker.state.rep_count == 0
    assert tracker.state.floor_y is None
