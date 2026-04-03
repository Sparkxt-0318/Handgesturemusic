# config.py
# Central configuration for Hand Gesture MIDI Controller
# Edit this file to customize gesture thresholds, CC assignments, and smoothing.

# ---------------------------------------------------------------------------
# MIDI CC Assignments
# Map each gesture feature to a MIDI CC number (0–127).
# Change the CC numbers here to remap without touching core logic.
# ---------------------------------------------------------------------------
CC_WRIST_Y       = 1    # Wrist vertical position  → Mod Wheel / volume automation
CC_WRIST_Y_ALT   = 7    # Same signal, mirrored     → Volume fader
CC_PINCH         = 74   # Thumb-index distance      → Filter Cutoff
CC_OPENNESS      = 91   # Hand openness             → Reverb send
CC_INDEX_X       = 10   # Index fingertip X pos     → Pan / LFO rate

# MIDI channel to send on (1-indexed, 1–16)
MIDI_CHANNEL = 1

# ---------------------------------------------------------------------------
# Gesture Thresholds
# All distances are in normalized image coordinates (0.0–1.0).
# ---------------------------------------------------------------------------

# Thumb-index distance below this value triggers a PINCH (sends note-on)
PINCH_THRESHOLD = 0.05

# Hand openness: average fingertip spread from palm centre.
# Values below this are treated as "closed fist".
OPENNESS_MIN = 0.05
OPENNESS_MAX = 0.35   # spread at which CC reaches 127

# ---------------------------------------------------------------------------
# Smoothing
# Exponential moving average alpha applied to all CC values.
# Lower = smoother but more latency. Range 0.0–1.0.
# Overridden by --smooth CLI argument.
# ---------------------------------------------------------------------------
DEFAULT_SMOOTH_ALPHA = 0.3

# ---------------------------------------------------------------------------
# Hand & Camera Defaults
# Overridden by CLI arguments.
# ---------------------------------------------------------------------------
DEFAULT_CAMERA_INDEX = 0
DEFAULT_HAND = "both"           # "left", "right", or "both"
DEFAULT_MIDI_PORT = "IAC Driver Bus 1"

# ---------------------------------------------------------------------------
# MediaPipe Model
# Place hand_landmarker.task in the project root (same folder as main.py).
# Download from:
# https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task
# ---------------------------------------------------------------------------
MODEL_PATH = "hand_landmarker.task"

# Maximum number of hands to detect simultaneously
MAX_NUM_HANDS = 2

# Minimum confidence thresholds for detection and tracking
DETECTION_CONFIDENCE  = 0.5
TRACKING_CONFIDENCE   = 0.5
PRESENCE_CONFIDENCE   = 0.5

# ---------------------------------------------------------------------------
# Display
# ---------------------------------------------------------------------------
WINDOW_TITLE = "Hand Gesture MIDI Controller"
TARGET_FPS   = 30

# Landmark indices (MediaPipe Hand Landmark model)
WRIST        = 0
THUMB_TIP    = 4
INDEX_TIP    = 8
MIDDLE_TIP   = 12
RING_TIP     = 16
PINKY_TIP    = 20
INDEX_MCP    = 5    # Index finger knuckle (palm centre proxy)

# Pinch note (sent on MIDI_CHANNEL when a pinch is detected)
PINCH_NOTE     = 60   # Middle C
PINCH_VELOCITY = 100
