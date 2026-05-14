"""DLAI - Real-time deadlift form analysis."""

import os as _os

# Suppress noisy OpenCV C++ warnings (must be set before cv2 is imported)
_os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")
