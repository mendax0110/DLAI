"""Rep counting and velocity tracking via vertical bar displacement."""

from dataclasses import dataclass, field


@dataclass
class TrackerState:
    """Mutable state maintained by :class:`RepTracker`."""
    floor_y: float | None = None
    is_lifting: bool = False
    rep_count: int = 0
    rep_start_frame: int | None = None
    current_displacement: float = 0.0
    current_velocity: float = 0.0
    live_rep_time: float = 0.0
    avg_rep_time: float = 0.0
    peak_velocity: float = 0.0
    displacement_history: list[float] = field(default_factory=list)
    velocity_history: list[float] = field(default_factory=list)
    time_history: list[float] = field(default_factory=list)
    rep_times: list[float] = field(default_factory=list)


class RepTracker:
    """Count reps and compute velocity by tracking vertical bar position.

    Args:
        lift_threshold: Upward displacement (px) to start a rep.
        drop_threshold: Return displacement (px) to complete a rep.
    """

    def __init__(self, lift_threshold: int = 40, drop_threshold: int = 35):
        self._lift_threshold = lift_threshold
        self._drop_threshold = drop_threshold
        self._state = TrackerState()

    @property
    def state(self) -> TrackerState:
        return self._state

    def reset(self) -> None:
        self._state = TrackerState()

    def update(self, weight_center_y: float | None, frame_index: int, fps: float) -> None:
        """Feed a new frame observation and update internal state."""
        s = self._state
        current_time = frame_index / fps

        if weight_center_y is not None:
            if s.floor_y is None:
                s.floor_y = weight_center_y
            s.current_displacement = max(0.0, s.floor_y - weight_center_y)
            prev = s.displacement_history[-1] if s.displacement_history else 0.0
            s.current_velocity = s.current_displacement - prev
        else:
            s.current_displacement = s.displacement_history[-1] if s.displacement_history else 0.0
            s.current_velocity = 0.0

        s.displacement_history.append(s.current_displacement)
        s.velocity_history.append(s.current_velocity)
        s.time_history.append(current_time)

        if weight_center_y is not None and s.floor_y is not None:
            bar_above = weight_center_y < (s.floor_y - self._lift_threshold)
            bar_at_floor = weight_center_y > (s.floor_y - self._drop_threshold)

            if bar_above and not s.is_lifting:
                s.is_lifting = True
                s.rep_start_frame = frame_index

            if s.is_lifting:
                s.live_rep_time = (frame_index - (s.rep_start_frame or frame_index)) / fps
                if bar_at_floor:
                    s.is_lifting = False
                    s.rep_count += 1
                    s.rep_times.append(s.live_rep_time)
                    s.live_rep_time = 0.0

        s.avg_rep_time = sum(s.rep_times) / len(s.rep_times) if s.rep_times else 0.0
        recent = s.velocity_history[-30:] if s.velocity_history else [0.0]
        s.peak_velocity = max(recent)
