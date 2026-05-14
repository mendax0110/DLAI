/** Real-time metrics streamed from the analysis pipeline. */
export interface Metrics {
  rep_count: number;
  live_time: number;
  avg_time: number;
  peak_velocity: number;
  hip_angle: number;
  displacement: number;
  velocity: number;
  phase: string;
  form_message: string;
  form_severity: "good" | "warning" | "danger";
  is_lifting: boolean;
  timestamp: number;
}

/** Camera device information returned by the ``/api/cameras`` endpoint. */
export interface CameraInfo {
  index: number;
  name: string;
  width: number;
  height: number;
  fps: number;
}

/** Summary statistics for the training dataset. */
export interface DatasetStats {
  total_frames: number;
  labeled_frames: number;
  unlabeled_frames: number;
  device?: string;
}

/** Progress update received via WebSocket during model training. */
export interface TrainingProgress {
  status: "starting" | "completed" | "cancelled" | "error";
  epoch?: number;
  total_epochs?: number;
  model_path?: string;
  message?: string;
  stats?: DatasetStats;
}

/** A single bounding-box annotation in normalised YOLO format. */
export interface BBoxAnnotation {
  class_id: number;
  x_center: number;
  y_center: number;
  width: number;
  height: number;
  label: string;
}

/** Application mode selector. */
export type AppMode = "live" | "learn";
