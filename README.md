# Hand Gesture MIDI Controller for Logic Pro X

Control Logic Pro X parameters in real time using hand gestures detected via your webcam.

Your hand movements are translated into **MIDI CC messages** that Logic Pro X receives through macOS's built-in **IAC Driver** — no extra apps, no Max/MSP, no OSC bridges required.

---

## How It Works

```
Webcam → MediaPipe HandLandmarker → GestureMapper → rtmidi → IAC Bus → Logic Pro X
```

| Gesture | CC | Default Assignment |
|---|---|---|
| Wrist height (raise/lower hand) | CC 1 | Mod Wheel / volume automation |
| Wrist height (mirrored) | CC 7 | Volume fader |
| Thumb ↔ Index pinch distance | CC 74 | Filter Cutoff |
| Hand openness (spread fingers) | CC 91 | Reverb Send |
| Index fingertip left/right | CC 10 | Pan |
| Pinch gesture (close thumb+index) | Note C4 | Trigger / gate |

All mappings are in `config.py` and can be changed without touching core code.

---

## Prerequisites

- macOS (10.15 Catalina or later recommended)
- Logic Pro X
- Python 3.10+
- Built-in or USB webcam

---

## Installation

### 1. Enable the IAC Driver (one-time setup)

The IAC (Inter-Application Communication) Driver is a virtual MIDI bus built into macOS.

1. Open **Audio MIDI Setup** (in `/Applications/Utilities/` or search Spotlight)
2. Go to **Window → MIDI Studio** (⌘+2)
3. Double-click **IAC Driver**
4. Check **"Device is online"**
5. Confirm at least one bus exists (default: **Bus 1**)
6. Close the window — Logic Pro X will now see "IAC Driver Bus 1" as a MIDI input

### 2. Install Python dependencies

```bash
pip install mediapipe opencv-python python-rtmidi mido
```

Or using the provided requirements file:

```bash
pip install -r requirements.txt
```

> **Tip:** Use a virtual environment to keep dependencies isolated:
> ```bash
> python3 -m venv .venv && source .venv/bin/activate
> pip install -r requirements.txt
> ```

### 3. Download the MediaPipe Hand Landmark model

```bash
curl -O https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task
```

Place `hand_landmarker.task` in the **same folder as `main.py`** (the project root).

---

## Running the App

```bash
python main.py
```

A window will open showing your webcam feed with the hand skeleton overlaid and live CC value readouts in the corner.

**Press `Q`** in the video window to quit cleanly.

### CLI Options

| Flag | Default | Description |
|---|---|---|
| `--camera INT` | `0` | Webcam index (0 = built-in, 1 = first external) |
| `--hand left/right/both` | `right` | Which hand(s) to track |
| `--smooth FLOAT` | `0.3` | EMA smoothing alpha (0=frozen, 1=raw, lower=smoother) |
| `--midi-port STRING` | `"IAC Driver Bus 1"` | MIDI port name (substring match) |
| `--model PATH` | `hand_landmarker.task` | Path to MediaPipe model file |
| `--debug` | off | Print raw landmark coords and CC values to stdout |

**Examples:**

```bash
# Use left hand, heavier smoothing
python main.py --hand left --smooth 0.15

# Use external webcam (index 1), debug output
python main.py --camera 1 --debug

# Explicit port name
python main.py --midi-port "IAC Driver Bus 1"
```

---

## Logic Pro X Integration

### Setting Up MIDI Learn (Smart Controls)

Smart Controls let you map any Logic parameter to incoming MIDI CC with two clicks.

1. Open Logic Pro X with a project loaded
2. Press **`B`** to open Smart Controls
3. Click **"Learn"** in the Smart Controls Inspector (or right-click any knob → **"Learn Assignment"**)
4. Move your hand to send the corresponding CC
5. Logic assigns the knob to that CC — done

**Suggested mappings:**

| Logic Parameter | CC | Gesture |
|---|---|---|
| Channel volume (fader) | CC 7 | Raise/lower your wrist |
| Filter Cutoff | CC 74 | Pinch / spread thumb and index |
| Reverb Send | CC 91 | Open / close your whole hand |
| Stereo Pan | CC 10 | Move index finger left/right |
| Mod Wheel | CC 1 | Raise/lower your wrist |

### Setting Up a MIDI Environment (for channel strip automation)

For more advanced routing (e.g., controlling multiple tracks):

1. Go to **Window → MIDI Environment** (⌥⌘E)
2. Add a new **Monitor** object to see incoming CC
3. The IAC Driver Bus 1 appears under **Clicks & Ports** layer

---

## Project Structure

```
.
├── main.py          # Entry point — camera loop, display, CLI args
├── extractor.py     # MediaPipe webcam capture + landmark extraction
├── mapper.py        # Landmark → MIDI CC values + smoothing
├── midi_sender.py   # rtmidi wrapper — sends CC/notes to IAC bus
├── config.py        # All thresholds, CC assignments, defaults
├── requirements.txt # pip dependencies
└── hand_landmarker.task  # (download separately — see above)
```

---

## Customising Gestures

All gesture → CC assignments are in `config.py`. To change a CC number, just edit the constant there.

To **add a new gesture**, follow the guide in `mapper.py` (look for the `HOW TO ADD A NEW GESTURE` comment block at the top of the file).

---

## Troubleshooting

| Problem | Solution |
|---|---|
| "Cannot open camera" | Try `--camera 1` or check System Preferences → Security → Camera |
| No MIDI in Logic Pro X | Verify IAC Driver is enabled (step 1) and `--midi-port` matches port name |
| Virtual port opened instead of IAC | Enable IAC Driver in Audio MIDI Setup — see step 1 |
| Hand tracking jittery | Lower `--smooth` value (e.g. `--smooth 0.1`) |
| High CPU usage | Reduce resolution or frame rate in `config.py` (TARGET_FPS) |
| `ModuleNotFoundError: mediapipe` | Run `pip install mediapipe` inside the correct venv |
| Model file not found | Download `hand_landmarker.task` and place it in the project root |

---

## App Store Considerations

To distribute this app on the macOS App Store:

- Wrap in a native macOS app shell using **PyInstaller** or **Briefcase** to bundle the Python runtime and dependencies
- Add a **`NSCameraUsageDescription`** key to `Info.plist` (required for camera access under sandboxing)
- The IAC Driver MIDI access requires the **`com.apple.security.device.audio-input`** entitlement or use of **CoreMIDI** via a native wrapper
- Confirm App Store guidelines on bundled Python runtimes (consider using a Swift/Objective-C native app with embedded Python via `PythonKit` for full sandbox compliance)

---

## License

MIT License — free to use, modify, and distribute.
