# Architecture

## Overview

DLAI is a full-stack application with a Python backend and React frontend
communicating over WebSocket for real-time video streaming and control.

```
┌──────────────┐     WebSocket      ┌─────────────────┐
│   Browser    │◄──────────────────►│   FastAPI        │
│  (React/TS)  │   binary frames    │   Server         │
│              │   JSON metrics     │                  │
└──────────────┘                    └────────┬─────────┘
                                             │
                                    ┌────────▼─────────┐
                                    │    Pipeline       │
                                    │  ┌─────────────┐  │
                                    │  │  Detector    │  │
                                    │  │  (YOLO)      │  │
                                    │  ├─────────────┤  │
                                    │  │  Pose        │  │
                                    │  │  (YOLO-pose) │  │
                                    │  ├─────────────┤  │
                                    │  │  Analyzer    │  │
                                    │  ├─────────────┤  │
                                    │  │  Tracker     │  │
                                    │  └─────────────┘  │
                                    └───────────────────┘
```

## Backend

### Modules

- **`dlai.server`** — FastAPI application with WebSocket endpoint and
  REST APIs for camera listing and training stats.
- **`dlai.pipeline`** — Orchestrates the detection → pose → analysis →
  tracking flow for each video frame.
- **`dlai.camera`** — Camera enumeration and OpenCV video capture.
- **`dlai.config`** — Pydantic configuration models.
- **`dlai.engine.detector`** — YOLO object detector for barbell equipment.
- **`dlai.engine.pose`** — YOLO pose estimator for body keypoints.
- **`dlai.engine.analyzer`** — Lift-phase classification and form evaluation.
- **`dlai.engine.tracker`** — Rep counting via vertical bar displacement.
- **`dlai.engine.trainer`** — Training data management and YOLO fine-tuning.

### WebSocket Protocol

The WebSocket at `/ws` accepts JSON commands and sends binary frames
(JPEG) interleaved with JSON messages.

**Client → Server actions:**

| Action           | Payload                                      |
| ---------------- | -------------------------------------------- |
| `start`          | `camera_index`, `model_path`                 |
| `stop`           | —                                            |
| `reset`          | —                                            |
| `preview`        | `camera_index`                               |
| `capture`        | —                                            |
| `annotate`       | `frame_id`, `annotations[]`                  |
| `train`          | `epochs`, `patience`, `freeze`, `base_model` |
| `stop_training`  | —                                            |

**Server → Client messages:**

| Type                | Payload                                    |
| ------------------- | ------------------------------------------ |
| `status`            | `"started"`, `"stopped"`, `"preview"`      |
| `metrics`           | Metrics dict (see types)                   |
| `capture`           | `{frame_id, stats}`                        |
| `annotated`         | `{frame_id, stats}`                        |
| `training_progress` | `{status, epoch, model_path, message, …}`  |
| `error`             | Error message string                       |

## Frontend

Built with React 19, TypeScript, Vite, and Tailwind CSS 4.

### Components

- **`App`** — Root component with mode toggle and layout.
- **`Controls`** — Camera selector and start/stop buttons.
- **`VideoFeed`** — Renders the live video stream.
- **`MetricsPanel`** — Displays rep count, phase, angles.
- **`Charts`** — Real-time displacement and velocity charts (Recharts).
- **`AnnotationCanvas`** — Bounding-box drawing for training data.
- **`TrainingPanel`** — Dataset stats and model training controls.

### Hooks

- **`useWebSocket`** — Manages the WebSocket connection lifecycle,
  binary frame handling, and JSON message dispatch.
