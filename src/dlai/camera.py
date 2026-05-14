"""Camera enumeration and video-capture streaming.

Provides :func:`enumerate_cameras` for device discovery and
:class:`CameraStream` for continuous frame reading.  On Windows the
DirectShow backend is used; concurrent camera probes are serialized
via a threading lock to avoid heap corruption.
"""

import logging
import threading
import time
from dataclasses import dataclass

import cv2

log = logging.getLogger(__name__)

_camera_cache: list["CameraInfo"] | None = None
_camera_cache_time: float = 0
_camera_lock = threading.Lock()
_CACHE_TTL = 30.0  # seconds


@dataclass
class CameraInfo:
    index: int
    name: str
    width: int
    height: int
    fps: float


def enumerate_cameras(max_index: int = 4) -> list[CameraInfo]:
    """Enumerate available cameras. Results are cached and access is serialized
    to avoid DirectShow heap corruption from concurrent probes."""
    global _camera_cache, _camera_cache_time

    now = time.monotonic()
    if _camera_cache is not None and (now - _camera_cache_time) < _CACHE_TTL:
        return _camera_cache

    if not _camera_lock.acquire(timeout=10):
        log.warning("Camera enumeration lock timeout, returning cached or empty")
        return _camera_cache or []

    try:
        # Re-check cache after acquiring lock
        now = time.monotonic()
        if _camera_cache is not None and (now - _camera_cache_time) < _CACHE_TTL:
            return _camera_cache

        cameras = []
        for i in range(max_index):
            cap = None
            try:
                cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
                if not cap.isOpened():
                    continue
                cameras.append(
                    CameraInfo(
                        index=i,
                        name=f"Camera {i}",
                        width=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                        height=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                        fps=cap.get(cv2.CAP_PROP_FPS) or 30.0,
                    )
                )
            except Exception:
                log.debug("Error probing camera index %d, skipping", i)
            finally:
                if cap is not None:
                    try:
                        cap.release()
                    except Exception:
                        pass
            # Stop probing after first miss to avoid unnecessary DirectShow calls
            if not cameras or cameras[-1].index != i:
                if cameras:
                    break

        log.info("Found %d camera(s)", len(cameras))
        _camera_cache = cameras
        _camera_cache_time = time.monotonic()
        return cameras
    finally:
        _camera_lock.release()


class CameraStream:
    """Wraps an OpenCV :class:`cv2.VideoCapture` for continuous reading.

    Args:
        source: Camera index (int) or video file path (str).
        width: Requested frame width.
        height: Requested frame height.
        fps: Requested frame rate.
    """

    def __init__(
        self,
        source: int | str = 0,
        width: int = 1280,
        height: int = 720,
        fps: int = 30,
    ):
        self._source = source
        self._width = width
        self._height = height
        self._fps = float(fps)
        self._cap: cv2.VideoCapture | None = None

    def open(self) -> None:
        """Open the video source.  Raises :exc:`RuntimeError` on failure."""
        if isinstance(self._source, int):
            self._cap = cv2.VideoCapture(self._source, cv2.CAP_DSHOW)
            if not self._cap.isOpened():
                self._cap = cv2.VideoCapture(self._source)
        else:
            self._cap = cv2.VideoCapture(self._source)

        if not self._cap.isOpened():
            raise RuntimeError(f"Cannot open source: {self._source}")

        if isinstance(self._source, int):
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._width)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._height)
            self._cap.set(cv2.CAP_PROP_FPS, self._fps)

        w = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        f = self._cap.get(cv2.CAP_PROP_FPS) or self._fps

        if w == 0 or h == 0:
            log.warning("Camera reported 0x0, retrying open...")
            self._cap.release()
            time.sleep(0.5)
            self._cap = cv2.VideoCapture(self._source, cv2.CAP_DSHOW)
            if self._cap.isOpened() and isinstance(self._source, int):
                self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._width)
                self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._height)
                self._cap.set(cv2.CAP_PROP_FPS, self._fps)
            w = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            f = self._cap.get(cv2.CAP_PROP_FPS) or self._fps

        log.info("Source %s opened: %dx%d @ %.1f FPS", self._source, w, h, f)

    def read(self):
        """Read a single frame.  Returns ``None`` on failure."""
        if self._cap is None:
            raise RuntimeError("Camera not opened")
        try:
            ret, frame = self._cap.read()
        except cv2.error:
            return None
        if not ret:
            return None
        return frame

    @property
    def fps(self) -> float:
        if self._cap is None:
            return self._fps
        return self._cap.get(cv2.CAP_PROP_FPS) or self._fps

    @property
    def resolution(self) -> tuple[int, int]:
        if self._cap is None:
            return self._width, self._height
        return (
            int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        )

    def close(self) -> None:
        """Release the underlying capture device."""
        if self._cap:
            try:
                self._cap.release()
            except Exception:
                log.debug("Error releasing camera capture", exc_info=True)
            finally:
                self._cap = None
            # Brief pause so DirectShow fully releases the device
            time.sleep(0.3)

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *args):
        self.close()
