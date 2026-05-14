# Quick Start

## Prerequisites

- Python 3.11+
- Node.js 18+ with pnpm
- A webcam
- (Optional) NVIDIA GPU with CUDA for faster training

## Installation

```bash
# Clone the repository
git clone <repo-url>
cd DLAI

# Install all dependencies
make setup
```

This installs Python dependencies via [uv](https://docs.astral.sh/uv/)
and frontend dependencies via pnpm.

## Running

Start the backend server:

```bash
make server
```

In a second terminal, start the frontend dev server:

```bash
make web
```

Or build the frontend and serve everything from the backend:

```bash
make build
make server
```

Then open <http://localhost:8000> in your browser.

## Usage

### Live Mode

1. Select your camera from the dropdown.
2. Set the model path (default: `models/best.pt`).
3. Click **Start** to begin real-time analysis.
4. Metrics (reps, hip angle, form feedback) update live in the side panel.

### Learn Mode

1. Toggle to **Learn** mode in the header.
2. Click **Preview** to start the camera feed.
3. Capture frames, draw bounding boxes, and save labels.
4. Train a custom model from the Training panel.

See the [Training Guide](training.md) for detailed instructions.
