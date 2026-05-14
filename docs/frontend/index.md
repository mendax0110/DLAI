# Frontend (TypeScript / React)

The frontend is built with React 19, TypeScript, and Vite.  Full API
documentation is generated with [TypeDoc](https://typedoc.org/).

## Components

### `App`
Root component.  Manages the WebSocket connection, mode toggle
(Live / Learn), and top-level layout.

### `VideoFeed`
Renders the live video stream as a sequence of Blob-URL images
received over the WebSocket.

### `MetricsPanel`
Displays real-time lift metrics: rep count, phase, hip angle,
peak velocity, and form feedback with colour-coded severity.

### `Charts`
Rolling displacement and velocity line charts (powered by Recharts).
Maintains a sliding window of the last 120 data points.

### `Controls`
Header bar with camera selector dropdown, model path input, and
start / stop / reset buttons.  Adapts to the current mode.

### `AnnotationCanvas`
Interactive canvas for drawing bounding-box annotations on captured
frames.  Supports class selection (Weight / Rod) and undo.

### `TrainingPanel`
Side panel showing dataset statistics and training controls
(epochs, patience, freeze).  Training runs via WebSocket with
progress feedback.

## Hooks

### `useWebSocket(url)`
Manages the WebSocket lifecycle.  Handles binary JPEG frames,
JSON message dispatch, and exposes `send()` / `clearError()`
callbacks.

## Types

All shared TypeScript interfaces are defined in `web/src/types/index.ts`:

- `Metrics` — real-time analysis metrics
- `CameraInfo` — camera device descriptor
- `DatasetStats` — training dataset summary
- `TrainingProgress` — training status updates
- `BBoxAnnotation` — normalised bounding box
- `AppMode` — `"live" | "learn"`

## Building the TypeDoc Documentation

```bash
cd web
pnpm typedoc
```

Output is written to `docs/_build/typedoc/`.
