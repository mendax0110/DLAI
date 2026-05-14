import { useEffect, useRef, useState } from "react";
import type { BBoxAnnotation } from "../types";

const CLASS_OPTIONS = [
  { id: 0, label: "Weight", color: "#22c55e" },
  { id: 1, label: "Rod", color: "#3b82f6" },
];

interface Props {
  frameUrl: string | null;
  onCapture: () => void;
  onAnnotate: (frameId: string, annotations: BBoxAnnotation[]) => void;
  lastCaptureId: string | null;
  capturing: boolean;
}

/**
 * Full-screen canvas for capturing video frames and drawing
 * bounding-box annotations for training data.
 *
 * Workflow: Preview → Capture → Draw boxes → Save Labels → Resume.
 * Uses pointer events with ``setPointerCapture`` for reliable drag.
 */
export function AnnotationCanvas({
  frameUrl,
  onCapture,
  onAnnotate,
  lastCaptureId,
  capturing,
}: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const imgRef = useRef<HTMLImageElement | null>(null);
  const drawRef = useRef<{ startX: number; startY: number } | null>(null);
  const dimsRef = useRef({ w: 0, h: 0, offX: 0, offY: 0 });

  const [annotations, setAnnotations] = useState<BBoxAnnotation[]>([]);
  const [selectedClass, setSelectedClass] = useState(0);
  const [frozenUrl, setFrozenUrl] = useState<string | null>(null);
  const [activeFrameId, setActiveFrameId] = useState<string | null>(null);

  const isFrozen = frozenUrl !== null;
  const displayUrl = isFrozen ? frozenUrl : frameUrl;

  // Set the frame ID when capture response arrives from the server
  useEffect(() => {
    if (lastCaptureId && lastCaptureId !== activeFrameId) {
      setActiveFrameId(lastCaptureId);
    }
  }, [lastCaptureId]);

  // Load and draw image
  useEffect(() => {
    if (!displayUrl || !canvasRef.current) return;
    const img = new Image();
    img.onload = () => {
      imgRef.current = img;
      fitAndRedraw();
    };
    img.src = displayUrl;
  }, [displayUrl]);

  // Redraw when annotations change
  useEffect(() => {
    fitAndRedraw();
  }, [annotations]);

  function fitAndRedraw() {
    const canvas = canvasRef.current;
    const container = containerRef.current;
    const img = imgRef.current;
    if (!canvas || !container || !img) return;

    canvas.width = container.clientWidth;
    canvas.height = container.clientHeight;

    const scale = Math.min(canvas.width / img.width, canvas.height / img.height);
    const w = img.width * scale;
    const h = img.height * scale;
    const offX = (canvas.width - w) / 2;
    const offY = (canvas.height - h) / 2;
    dimsRef.current = { w, h, offX, offY };

    const ctx = canvas.getContext("2d")!;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(img, offX, offY, w, h);

    // Draw saved annotations
    for (const ann of annotations) {
      const cls = CLASS_OPTIONS.find((c) => c.id === ann.class_id);
      const bx = offX + (ann.x_center - ann.width / 2) * w;
      const by = offY + (ann.y_center - ann.height / 2) * h;
      const bw = ann.width * w;
      const bh = ann.height * h;
      ctx.strokeStyle = cls?.color ?? "#fff";
      ctx.lineWidth = 2;
      ctx.strokeRect(bx, by, bw, bh);
      ctx.fillStyle = cls?.color ?? "#fff";
      ctx.font = "14px sans-serif";
      ctx.fillText(ann.label, bx + 4, by - 6);
    }
  }

  function getPos(e: React.PointerEvent) {
    const rect = canvasRef.current!.getBoundingClientRect();
    return { x: e.clientX - rect.left, y: e.clientY - rect.top };
  }

  function handlePointerDown(e: React.PointerEvent) {
    if (!isFrozen) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    canvas.setPointerCapture(e.pointerId);
    const pos = getPos(e);
    drawRef.current = { startX: pos.x, startY: pos.y };
  }

  function handlePointerMove(e: React.PointerEvent) {
    const start = drawRef.current;
    if (!start) return;
    const pos = getPos(e);

    // Redraw image + saved annotations, then draw preview box
    fitAndRedraw();
    const ctx = canvasRef.current?.getContext("2d");
    if (!ctx) return;
    const cls = CLASS_OPTIONS.find((c) => c.id === selectedClass);
    ctx.strokeStyle = cls?.color ?? "#fff";
    ctx.lineWidth = 2;
    ctx.setLineDash([5, 5]);
    ctx.strokeRect(start.startX, start.startY, pos.x - start.startX, pos.y - start.startY);
    ctx.setLineDash([]);
  }

  function handlePointerUp(e: React.PointerEvent) {
    const start = drawRef.current;
    if (!start || !isFrozen) return;
    drawRef.current = null;

    const canvas = canvasRef.current;
    if (canvas) canvas.releasePointerCapture(e.pointerId);

    const pos = getPos(e);
    const { offX, offY, w, h } = dimsRef.current;
    if (w === 0 || h === 0) return;

    const x1 = Math.max(0, (Math.min(start.startX, pos.x) - offX) / w);
    const y1 = Math.max(0, (Math.min(start.startY, pos.y) - offY) / h);
    const x2 = Math.min(1, (Math.max(start.startX, pos.x) - offX) / w);
    const y2 = Math.min(1, (Math.max(start.startY, pos.y) - offY) / h);

    const bw = x2 - x1;
    const bh = y2 - y1;

    if (bw > 0.01 && bh > 0.01) {
      const cls = CLASS_OPTIONS.find((c) => c.id === selectedClass)!;
      setAnnotations((prev) => [
        ...prev,
        {
          class_id: selectedClass,
          x_center: x1 + bw / 2,
          y_center: y1 + bh / 2,
          width: bw,
          height: bh,
          label: cls.label,
        },
      ]);
    }
  }

  function handleCapture() {
    const canvas = canvasRef.current;
    if (canvas) {
      setFrozenUrl(canvas.toDataURL("image/jpeg", 0.95));
    }
    setAnnotations([]);
    setActiveFrameId(null);
    onCapture();
  }

  function handleSave() {
    if (!activeFrameId || annotations.length === 0) return;
    onAnnotate(activeFrameId, annotations);
    setAnnotations([]);
    setFrozenUrl(null);
    setActiveFrameId(null);
  }

  function handleDiscard() {
    setAnnotations([]);
    setFrozenUrl(null);
    setActiveFrameId(null);
  }

  return (
    <div className="h-full flex flex-col">
      {isFrozen && (
        <div className="bg-amber-900/40 border-b border-amber-700 px-4 py-1.5 flex items-center rounded-t-lg">
          <span className="text-amber-300 text-xs font-medium">
            Frame captured — draw bounding boxes around Weight and Rod, then Save Labels
          </span>
          <button
            onClick={handleDiscard}
            className="ml-auto text-amber-400 hover:text-amber-200 text-xs cursor-pointer"
          >
            Discard &amp; Resume
          </button>
        </div>
      )}
      <div
        ref={containerRef}
        className="flex-1 bg-black rounded-b-lg overflow-hidden relative"
      >
        {displayUrl ? (
          <canvas
            ref={canvasRef}
            className={`w-full h-full ${isFrozen ? "cursor-crosshair" : "cursor-default"}`}
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerUp}
          />
        ) : (
          <div className="h-full flex items-center justify-center">
            <p className="text-gray-600 text-sm">
              Click Preview to start the camera feed
            </p>
          </div>
        )}
      </div>

      <div className="flex items-center gap-3 mt-3">
        {isFrozen && (
          <div className="flex items-center gap-2">
            <span className="text-xs text-gray-400">Class:</span>
            {CLASS_OPTIONS.map((cls) => (
              <button
                key={cls.id}
                onClick={() => setSelectedClass(cls.id)}
                className={`text-xs px-2 py-1 rounded cursor-pointer ${
                  selectedClass === cls.id
                    ? "ring-2 ring-white"
                    : "opacity-60 hover:opacity-100"
                }`}
                style={{ backgroundColor: cls.color + "33", color: cls.color }}
              >
                {cls.label}
              </button>
            ))}
          </div>
        )}

        <div className="ml-auto flex items-center gap-2">
          {isFrozen && (
            <>
              <span className="text-xs text-gray-400">
                {annotations.length} box{annotations.length !== 1 ? "es" : ""}
              </span>
              {annotations.length > 0 && (
                <button
                  onClick={() => setAnnotations((p) => p.slice(0, -1))}
                  className="bg-gray-700 hover:bg-gray-600 text-xs px-2 py-1 rounded cursor-pointer"
                >
                  Undo
                </button>
              )}
              <button
                onClick={handleSave}
                disabled={!activeFrameId || annotations.length === 0}
                className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-xs px-3 py-1 rounded cursor-pointer disabled:cursor-not-allowed font-medium"
              >
                {!activeFrameId
                  ? "Saving frame..."
                  : annotations.length === 0
                    ? "Draw boxes first"
                    : "Save Labels"}
              </button>
            </>
          )}

          {!isFrozen && (
            <button
              onClick={handleCapture}
              disabled={capturing || !frameUrl}
              className="bg-amber-600 hover:bg-amber-700 disabled:opacity-50 text-xs px-3 py-1 rounded cursor-pointer disabled:cursor-not-allowed font-medium"
            >
              Capture Frame
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
