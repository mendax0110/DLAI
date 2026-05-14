import asyncio
import json
import logging
from contextlib import asynccontextmanager
from dataclasses import asdict

import cv2
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .camera import CameraStream, enumerate_cameras
from .config import AppConfig
from .engine.trainer import (
    cancel_training,
    get_dataset_stats,
    save_annotations,
    save_frame,
    train_model,
)
from .pipeline import Pipeline

log = logging.getLogger(__name__)
_config = AppConfig()

# Connected WebSocket clients for broadcast
_connected_clients: set[WebSocket] = set()


async def _broadcast(msg: dict, exclude: WebSocket | None = None):
    """Send a JSON message to all connected clients except the sender."""
    data = json.dumps(msg)
    for client in list(_connected_clients):
        if client is exclude:
            continue
        try:
            await client.send_text(data)
        except Exception:
            pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("DLAI server starting on %s:%d", _config.host, _config.port)
    yield
    log.info("DLAI server shutting down")


app = FastAPI(title="DLAI", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/cameras")
def list_cameras():
    try:
        return [asdict(c) for c in enumerate_cameras()]
    except Exception:
        log.exception("Failed to enumerate cameras")
        return []


@app.get("/api/training/stats")
def training_stats():
    try:
        return get_dataset_stats()
    except Exception:
        log.exception("Failed to get dataset stats")
        return {"total_frames": 0, "labeled_frames": 0, "unlabeled_frames": 0}


@app.post("/api/training/start")
async def start_training(
    epochs: int = 50,
    base_model: str = "yolo11n.pt",
):
    try:
        loop = asyncio.get_event_loop()
        result_path = await loop.run_in_executor(
            None, train_model, epochs, base_model,
        )
        return {"status": "completed", "model_path": result_path}
    except ValueError as e:
        return {"status": "error", "message": str(e)}
    except Exception as e:
        log.exception("Training failed")
        return {"status": "error", "message": str(e)}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    _connected_clients.add(ws)
    log.info("Client connected (%d total)", len(_connected_clients))

    pipeline: Pipeline | None = None
    camera: CameraStream | None = None
    streaming = False
    preview_mode = False
    stream_video = True
    metrics_frame_counter = 0
    last_frame = None
    loop = asyncio.get_event_loop()

    async def stream_preview():
        nonlocal streaming, last_frame
        error_count = 0
        while streaming:
            if camera is None:
                await asyncio.sleep(0.05)
                continue
            try:
                frame = await loop.run_in_executor(None, camera.read)
            except Exception:
                error_count += 1
                if error_count <= 3:
                    log.warning("Error reading frame in preview")
                elif error_count == 4:
                    log.warning("Suppressing further preview read errors")
                backoff = min(1.0, 0.05 * error_count)
                await asyncio.sleep(backoff)
                continue
            if frame is None:
                error_count += 1
                backoff = min(1.0, 0.05 * error_count)
                await asyncio.sleep(backoff)
                continue
            error_count = 0
            last_frame = frame
            try:
                _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
                await ws.send_bytes(buf.tobytes())
            except Exception:
                streaming = False
                break
            await asyncio.sleep(0.033)  # ~30fps

    async def stream_frames():
        nonlocal streaming, last_frame, metrics_frame_counter
        while streaming:
            if camera is None or pipeline is None:
                await asyncio.sleep(0.05)
                continue

            try:
                frame = await loop.run_in_executor(None, camera.read)
            except Exception:
                log.warning("Error reading frame", exc_info=True)
                await asyncio.sleep(0.01)
                continue
            if frame is None:
                await asyncio.sleep(0.01)
                continue

            last_frame = frame

            try:
                result = await loop.run_in_executor(None, pipeline.process_frame, frame, camera.fps)
            except Exception:
                log.warning("Error processing frame", exc_info=True)
                await asyncio.sleep(0.01)
                continue

            try:
                if stream_video and result.annotated_frame is not None:
                    _, buf = cv2.imencode(
                        ".jpg", result.annotated_frame, [cv2.IMWRITE_JPEG_QUALITY, 75]
                    )
                    await ws.send_bytes(buf.tobytes())

                # Throttle metrics for non-video clients (ESP32) - send every 60 frames (~2s)
                metrics_frame_counter += 1
                if stream_video or metrics_frame_counter >= 60:
                    await ws.send_text(json.dumps({"type": "metrics", "data": result.metrics}))
                    metrics_frame_counter = 0
            except Exception:
                streaming = False
                break

            await asyncio.sleep(0.001)

    stream_task: asyncio.Task | None = None

    try:
        while True:
            raw = await ws.receive_text()
            msg = json.loads(raw)
            action = msg.get("action")

            if action == "start":
                if stream_task and not stream_task.done():
                    streaming = False
                    await stream_task
                if camera:
                    camera.close()

                stream_video = msg.get("stream_video", True)
                cam_idx = msg.get("camera_index", _config.camera.index)
                source = msg.get("video_path") or cam_idx
                model_path = msg.get("model_path", _config.model.detector_path)

                cfg = _config.model_copy()
                cfg.camera.index = cam_idx if isinstance(source, int) else 0
                cfg.model.detector_path = model_path

                try:
                    pipeline = Pipeline(cfg)
                except FileNotFoundError as e:
                    log.error("Pipeline init failed: %s", e)
                    await ws.send_text(json.dumps({
                        "type": "error",
                        "data": f"Model not found: {e}",
                    }))
                    continue
                except Exception as e:
                    log.exception("Pipeline init failed")
                    await ws.send_text(json.dumps({
                        "type": "error",
                        "data": f"Failed to initialize pipeline: {e}",
                    }))
                    continue

                camera = CameraStream(
                    source=source,
                    width=cfg.camera.width,
                    height=cfg.camera.height,
                    fps=cfg.camera.fps,
                )
                try:
                    await loop.run_in_executor(None, camera.open)
                except RuntimeError as e:
                    log.error("Camera open failed: %s", e)
                    await ws.send_text(json.dumps({
                        "type": "error",
                        "data": f"Cannot open camera/video: {e}",
                    }))
                    camera = None
                    pipeline = None
                    continue

                streaming = True
                preview_mode = False
                stream_task = asyncio.create_task(stream_frames())
                log.info("Started analysis stream with model %s", model_path)
                await ws.send_text(json.dumps({"type": "status", "data": "started"}))

            elif action == "trigger":
                # Remote trigger (ESP32/BLE) — broadcast to other clients only
                trigger_cmd = msg.get("command", "start")
                log.info("Remote trigger: %s", trigger_cmd)
                await _broadcast({"type": "trigger", "data": trigger_cmd}, exclude=ws)
                await ws.send_text(json.dumps({"type": "status", "data": f"trigger_{trigger_cmd}"}))

            elif action == "stop":
                streaming = False
                if stream_task and not stream_task.done():
                    await stream_task
                    stream_task = None
                if camera:
                    camera.close()
                    camera = None
                pipeline = None
                await ws.send_text(json.dumps({"type": "status", "data": "stopped"}))

            elif action == "reset":
                if pipeline:
                    pipeline.reset()
                await ws.send_text(json.dumps({"type": "status", "data": "reset"}))

            elif action == "preview":
                # Stream raw camera feed without needing a model
                if stream_task and not stream_task.done():
                    streaming = False
                    await stream_task
                if camera:
                    camera.close()

                cam_idx = msg.get("camera_index", _config.camera.index)
                source = msg.get("video_path") or cam_idx

                cfg = _config.model_copy()
                camera = CameraStream(
                    source=source,
                    width=cfg.camera.width,
                    height=cfg.camera.height,
                    fps=cfg.camera.fps,
                )
                try:
                    await loop.run_in_executor(None, camera.open)
                except RuntimeError as e:
                    log.error("Camera open failed: %s", e)
                    await ws.send_text(json.dumps({
                        "type": "error",
                        "data": f"Cannot open camera/video: {e}",
                    }))
                    camera = None
                    continue

                preview_mode = True  # noqa: F841
                pipeline = None
                streaming = True
                stream_task = asyncio.create_task(stream_preview())
                await ws.send_text(json.dumps({"type": "status", "data": "preview"}))

            elif action == "capture":
                # Save the current frame for training data
                if last_frame is None:
                    await ws.send_text(json.dumps({
                        "type": "error",
                        "data": "No frame available to capture",
                    }))
                    continue
                try:
                    frame_id = await loop.run_in_executor(None, save_frame, last_frame)
                    stats = get_dataset_stats()
                    await ws.send_text(json.dumps({
                        "type": "capture",
                        "data": {"frame_id": frame_id, "stats": stats},
                    }))
                except Exception as e:
                    log.exception("Frame capture failed")
                    await ws.send_text(json.dumps({
                        "type": "error",
                        "data": f"Capture failed: {e}",
                    }))

            elif action == "annotate":
                # Save bounding box annotations for a captured frame
                frame_id = msg.get("frame_id")
                annotations = msg.get("annotations", [])
                if not frame_id:
                    await ws.send_text(json.dumps({
                        "type": "error",
                        "data": "Missing frame_id",
                    }))
                    continue
                try:
                    await loop.run_in_executor(
                        None, save_annotations, frame_id, annotations,
                    )
                    stats = get_dataset_stats()
                    await ws.send_text(json.dumps({
                        "type": "annotated",
                        "data": {"frame_id": frame_id, "stats": stats},
                    }))
                except Exception as e:
                    log.exception("Annotation save failed")
                    await ws.send_text(json.dumps({
                        "type": "error",
                        "data": f"Annotation failed: {e}",
                    }))

            elif action == "train":
                train_epochs = msg.get("epochs", 50)
                train_base = msg.get("base_model", "yolo11n.pt")
                train_patience = msg.get("patience", 15)
                train_freeze = msg.get("freeze", 10)

                async def run_training():
                    try:
                        await ws.send_text(json.dumps({
                            "type": "training_progress",
                            "data": {
                                "status": "starting",
                                "epoch": 0,
                                "total_epochs": train_epochs,
                            },
                        }))
                        result_path = await loop.run_in_executor(
                            None, train_model, train_epochs, train_base,
                            640, train_patience, -1, train_freeze, None,
                        )
                        stats = get_dataset_stats()
                        await ws.send_text(json.dumps({
                            "type": "training_progress",
                            "data": {
                                "status": "completed",
                                "model_path": result_path,
                                "stats": stats,
                            },
                        }))
                    except ValueError as e:
                        await ws.send_text(json.dumps({
                            "type": "training_progress",
                            "data": {"status": "error", "message": str(e)},
                        }))
                    except Exception as e:
                        log.exception("Training failed")
                        await ws.send_text(json.dumps({
                            "type": "training_progress",
                            "data": {"status": "error", "message": str(e)},
                        }))

                asyncio.create_task(run_training())

            elif action == "stop_training":
                cancel_training()
                await ws.send_text(json.dumps({
                    "type": "training_progress",
                    "data": {"status": "cancelled"},
                }))

    except WebSocketDisconnect:
        log.info("Client disconnected")
    finally:
        _connected_clients.discard(ws)
        streaming = False
        if stream_task and not stream_task.done():
            stream_task.cancel()
        if camera:
            camera.close()


if _config.static_dir.exists():
    app.mount("/", StaticFiles(directory=str(_config.static_dir), html=True), name="static")
