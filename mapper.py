# mapper.py
# Translates raw MediaPipe hand landmarks into MIDI CC values (0–127).
# Applies exponential moving average smoothing to reduce jitter.
#
# -------------------------------------------------------------------------
# HOW TO ADD A NEW GESTURE
# -------------------------------------------------------------------------
# 1. Open config.py and add a new CC constant, e.g.:
#        CC_MY_GESTURE = 20
#
# 2. Add a new method to GestureMapper, e.g.:
#        def _compute_my_gesture(self, lm: list[dict]) -> float:
#            # lm is a list of 21 dicts: {x, y, z} in normalized coords
#            # Return a float in [0.0, 1.0]
#            return lm[config.SOME_LANDMARK]["y"]
#
# 3. Inside `compute_cc_values`, call your method and add it to `raw`:
#        raw[config.CC_MY_GESTURE] = self._compute_my_gesture(lm)
#
# 4. The smoothing + scaling to 0–127 is handled automatically.
# -------------------------------------------------------------------------

import math
import config


def _dist(a: dict, b: dict) -> float:
    """Euclidean distance between two normalized landmarks (x, y only)."""
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"])


def _clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


def _scale_to_midi(value: float, in_min: float = 0.0, in_max: float = 1.0) -> int:
    """Map a float in [in_min, in_max] to an integer in [0, 127]."""
    normalized = _clamp((value - in_min) / (in_max - in_min + 1e-9))
    return int(round(normalized * 127))


class GestureMapper:
    """
    Converts per-frame landmark data into a dict of {CC_number: 0–127}.

    Keeps a smoothed state so the caller can call compute_cc_values() every
    frame; if no hand is detected the last known values are returned unchanged.
    """

    def __init__(self, smooth_alpha: float = config.DEFAULT_SMOOTH_ALPHA):
        """
        Args:
            smooth_alpha: EMA alpha. 1.0 = no smoothing, 0.0 = frozen.
        """
        self.alpha = smooth_alpha
        # Smoothed raw gesture values (float 0–1)
        self._smooth: dict[int, float] = {
            config.CC_WRIST_Y:     0.5,
            config.CC_WRIST_Y_ALT: 0.5,
            config.CC_PINCH:       0.0,
            config.CC_OPENNESS:    0.5,
            config.CC_INDEX_X:     0.5,
        }
        # Track pinch state to emit note-on/off edges
        self._pinched = False

    # ------------------------------------------------------------------
    # Individual gesture computations — each returns float in [0.0, 1.0]
    # ------------------------------------------------------------------

    def _compute_wrist_y(self, lm: list) -> float:
        """
        Wrist vertical position.
        y=0 is top of frame, y=1 is bottom.
        We invert so raising the hand → higher CC value (more natural).
        """
        return 1.0 - lm[config.WRIST]["y"]

    def _compute_wrist_y_mirrored(self, lm: list) -> float:
        """Same as wrist Y (for CC7 volume fader — same physical gesture)."""
        return self._compute_wrist_y(lm)

    def _compute_pinch(self, lm: list) -> float:
        """
        Thumb-tip to index-tip distance, normalized by hand size.
        Returns 0.0 when fully pinched, 1.0 when fully open.
        Hand size is estimated as wrist-to-middle-MCP distance.
        """
        hand_size = _dist(lm[config.WRIST], lm[config.INDEX_MCP]) + 1e-9
        raw_dist  = _dist(lm[config.THUMB_TIP], lm[config.INDEX_TIP])
        normalized = _clamp(raw_dist / (hand_size * 0.8))
        return normalized

    def _compute_openness(self, lm: list) -> float:
        """
        Average distance of all five fingertips from the palm centre (wrist).
        Scaled between OPENNESS_MIN and OPENNESS_MAX defined in config.
        """
        tips = [
            lm[config.THUMB_TIP],
            lm[config.INDEX_TIP],
            lm[config.MIDDLE_TIP],
            lm[config.RING_TIP],
            lm[config.PINKY_TIP],
        ]
        palm   = lm[config.WRIST]
        avg_d  = sum(_dist(t, palm) for t in tips) / len(tips)
        return _clamp(
            (avg_d - config.OPENNESS_MIN) / (config.OPENNESS_MAX - config.OPENNESS_MIN)
        )

    def _compute_index_x(self, lm: list) -> float:
        """
        Horizontal position of index fingertip.
        x=0 is left edge, x=1 is right edge.
        Mirrored so moving right → higher CC (feels natural for panning).
        """
        return lm[config.INDEX_TIP]["x"]

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def compute_cc_values(
        self, hand_data: list
    ) -> tuple[dict, bool]:
        """
        Compute smoothed CC values from a list of hand landmark dicts
        (as returned by HandExtractor.process).

        If hand_data is empty (no hand detected) the last known smoothed
        values are returned unchanged — we never send zeros on loss of track.

        Returns:
            cc_dict (dict[int, int]):  {CC_number: value 0–127}
            pinch_triggered (bool):    True on the frame a new pinch starts
        """
        pinch_triggered = False

        if hand_data:
            # Prefer right hand for each gesture; fall back to left if only one hand present.
            # With both hands: right hand drives wrist/openness/pinch, left drives index X.
            right_hands = [h for h in hand_data if h["handedness"] == "Right"]
            left_hands  = [h for h in hand_data if h["handedness"] == "Left"]
            primary_lm  = (right_hands or left_hands)[0]["landmarks"]
            secondary_lm = (left_hands or right_hands)[0]["landmarks"]

            raw: dict[int, float] = {
                config.CC_WRIST_Y:     self._compute_wrist_y(primary_lm),
                config.CC_WRIST_Y_ALT: self._compute_wrist_y_mirrored(primary_lm),
                config.CC_PINCH:       self._compute_pinch(primary_lm),
                config.CC_OPENNESS:    self._compute_openness(primary_lm),
                config.CC_INDEX_X:     self._compute_index_x(secondary_lm),
            }

            # Exponential moving average
            for cc, value in raw.items():
                prev = self._smooth.get(cc, value)
                self._smooth[cc] = self.alpha * value + (1.0 - self.alpha) * prev

            # Detect pinch edge (transition from open → pinched)
            pinch_distance = self._smooth[config.CC_PINCH] / 127.0
            is_pinched = pinch_distance < (config.PINCH_THRESHOLD / 0.8)
            if is_pinched and not self._pinched:
                pinch_triggered = True
            self._pinched = is_pinched

        # Scale to 0–127
        cc_dict = {cc: int(round(v * 127)) for cc, v in self._smooth.items()}
        # Clamp just in case
        cc_dict = {cc: max(0, min(127, v)) for cc, v in cc_dict.items()}

        return cc_dict, pinch_triggered

    def get_debug_info(self, lm_list: list) -> dict:
        """
        Return a dict of raw (unsmoothed, unscaled) gesture values for
        debug printing. Only valid when a hand is detected.
        """
        if not lm_list:
            return {}
        lm = lm_list[0]["landmarks"]
        return {
            "wrist_y":   round(self._compute_wrist_y(lm), 3),
            "pinch":     round(self._compute_pinch(lm), 3),
            "openness":  round(self._compute_openness(lm), 3),
            "index_x":   round(self._compute_index_x(lm), 3),
        }
