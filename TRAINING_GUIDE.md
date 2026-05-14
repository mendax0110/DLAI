# DLAI Training Guide

How to train a reliable deadlift detector model using the DLAI learning mode.

---

## Overview

DLAI uses a YOLO object detection model to find **Weights** (plates) and the **Rod** (barbell) in each frame. The pretrained base model (`yolo11n.pt`) knows general objects — you fine-tune it on your specific gym setup so it reliably detects your equipment.

## What You Need

- A camera positioned to capture your full lifting area
- A barbell with plates (your actual training setup)
- 15–30 minutes for data collection and labeling

## Step 1: Plan Your Captures

Variety in your training data matters more than raw quantity. Aim to cover:

| Variation         | Examples                                         |
| ----------------- | ------------------------------------------------ |
| **Lift phases**   | Setup on floor, mid-pull, lockout, lowering back  |
| **Camera angle**  | Side view, front-angled, 45° — pick your main one |
| **Lighting**      | Natural light, gym lights, mixed                  |
| **Distance**      | Close-up, mid-range, full-body in frame           |
| **Plate configs** | Different weight plates, empty bar                |
| **Background**    | With/without other equipment or people visible    |

## Step 2: Capture Frames

1. Open DLAI in your browser (`http://localhost:8000`)
2. Switch to **Learn** mode using the toggle in the header
3. Click **Preview** to start the camera feed
4. Position yourself and the barbell as you would during a lift
5. Click **Capture** to save a frame

### Capture Strategy

- **Walk through a full rep slowly** — capture at the bottom, mid-pull, lockout, and descent
- **Capture every 2–3 seconds** during a slow rep to get varied positions
- **Do multiple reps** and capture throughout
- **Move the camera slightly** between sets for angle variation
- **Change lighting** if possible (turn lights on/off, open/close blinds)

### How Many Frames?

| Frame Count | Expected Quality                              |
| ----------- | --------------------------------------------- |
| 20–50       | Basic detection, may miss unusual angles      |
| 50–100      | Solid detection for your primary setup        |
| 100–200     | Reliable across lighting and position changes |
| 200+        | Robust, handles edge cases well               |

> **Start with 50 well-labeled frames.** You can always add more and retrain.

## Step 3: Label Each Frame

After capturing, the frame freezes on screen. Now draw bounding boxes:

1. **Select the class** (Weight or Rod) from the class selector
2. **Click and drag** to draw a tight bounding box around the object
3. **Label every visible instance** — if you see 2 weight plates, draw 2 boxes
4. Click **Save Labels** when done
5. Click **Resume** to continue previewing and capture the next frame

### Labeling Tips

- **Be consistent** — always draw boxes the same way
- **Tight boxes** — minimize background inside the box, but include the full object
- **Don't skip objects** — if a weight plate is partially visible, still label it
- **Rod vs Weight** — the rod is the bar itself; weights are the plates on each end
- **Skip empty frames** — if no equipment is visible, discard the frame instead of saving empty labels

### Common Mistakes to Avoid

| Mistake                        | Why It Hurts                                   |
| ------------------------------ | ---------------------------------------------- |
| Box too large (lots of background) | Model learns to detect background, not objects |
| Missing objects in frame       | Model learns those positions are "not objects"  |
| Inconsistent class assignment  | Model gets confused between Weight and Rod      |
| Only one position/angle        | Model only works in that exact setup            |
| Too few frames                 | Model overfits, fails on real-world variation   |

## Step 4: Train the Model

1. Open the **Training** panel on the right side (Learn mode)
2. Check your dataset stats — ensure you have enough labeled frames
3. Configure settings:

| Setting      | Small Dataset (< 50) | Medium (50–100) | Large (100+) |
| ------------ | -------------------- | --------------- | ------------ |
| **Epochs**   | 100                  | 150             | 200          |
| **Patience** | 20                   | 25              | 30           |
| **Freeze**   | 10                   | 5               | 0            |

4. Click **Train Model**
5. Wait for training to complete (a few minutes on GPU, longer on CPU)

### What the Settings Mean

- **Epochs** — maximum training cycles through your data. More isn't always better; early stopping handles this.
- **Patience** — how many epochs without improvement before training stops automatically. Prevents wasted time.
- **Freeze** — how many model layers to keep frozen (not updated). High freeze = rely on pretrained knowledge (good for small datasets). Low freeze = learn everything from scratch (needs more data).

## Step 5: Test and Iterate

1. Switch to **Live** mode
2. Set the model path to `models/best.pt` (this is the default)
3. Click **Start** — you should see detection boxes on the barbell and plates
4. Do a few reps and observe:
   - Are weights consistently detected?
   - Does the rod get picked up?
   - Any false positives (boxes on random objects)?

### If Detection Is Poor

| Problem                  | Fix                                                    |
| ------------------------ | ------------------------------------------------------ |
| Misses weights sometimes | Capture more frames in those positions, retrain         |
| False positives          | Capture frames of the problematic objects, label correctly |
| Only works at one angle  | Add frames from different angles                        |
| Works at start, not mid-lift | Add more frames from mid-lift and lockout positions  |

Then go back to Learn mode, capture more targeted frames, label them, and retrain. Each iteration improves the model.

## Data Storage

Your training data is stored locally:

```
data/
├── images/
│   ├── train/    ← captured frames (.jpg)
│   └── val/      ← auto-split from train (20%)
├── labels/
│   ├── train/    ← annotation files (.txt, YOLO format)
│   └── val/      ← auto-split from train
└── dataset.yaml  ← generated config for training
```

The trained model is saved to:

```
models/
├── best.pt           ← your trained model (used by Live mode)
└── dlai_train/       ← full training output (logs, metrics, weights)
```

## Quick Reference

```
50+ labeled frames → Train → Test → Add more where it fails → Retrain
```

That's the whole loop. The model improves every iteration.
