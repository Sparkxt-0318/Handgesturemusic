# extractor.py
# Captures webcam frames and extracts 21-point hand landmarks using MediaPipe.
# Outputs a normalized landmark dict each frame for downstream processing.

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision
from mediapipe.framework.formats import landmark_pb2

import config


class HandExtractor:
    """
    Wraps MediaPipe HandLandmarker for real-time landmark extraction.

    Usage:
        extractor = HandExtractor(hand_filter="right")
        cap = cv2.VideoCapture(0)
        while True:
            ret, frame = cap.read()
            landmarks, annotated = extractor.process(frame)
            # landmarks: list of dicts, one per detected hand
            # annotated:  frame with skeleton drawn on it
    """

    def __init__(self, hand_filter: str = "right", model_path: str = config.MODEL_PATH):
        """
        Args:
            hand_filter: "left", "right", or "both" — which hands to keep.
            model_path:  path to hand_landmarker.task model file.
        """
        self.hand_filter = hand_filter.lower()

        # Build MediaPipe HandLandmarker in VIDEO mode for per-frame inference
        base_options = mp_python.BaseOptions(model_asset_path=model_path)
        options = mp_vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=mp_vision.RunningMode.VIDEO,
            num_hands=config.MAX_NUM_HANDS,
            min_hand_detection_confidence=config.DETECTION_CONFIDENCE,
            min_hand_presence_confidence=config.PRESENCE_CONFIDENCE,
            min_tracking_confidence=config.TRACKING_CONFIDENCE,
        )
        self.landmarker = mp_vision.HandLandmarker.create_from_options(options)
        self._timestamp_ms = 0

        # Drawing utilities
        self._mp_drawing = mp.solutions.drawing_utils
        self._mp_hands   = mp.solutions.hands

    def process(self, bgr_frame):
        """
        Run landmark detection on a single BGR frame.

        Returns:
            landmarks (list[dict]): One entry per detected (and filtered) hand.
                Each dict has:
                    "handedness": "Left" or "Right"
                    "landmarks":  list of 21 dicts {x, y, z} in [0,1] image coords
            annotated_frame (np.ndarray): BGR frame with skeleton overlay drawn.
        """
        # Convert BGR → RGB for MediaPipe
        rgb_frame = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        mp_image  = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

        self._timestamp_ms += int(1000 / config.TARGET_FPS)
        result = self.landmarker.detect_for_video(mp_image, self._timestamp_ms)

        landmarks_out   = []
        annotated_frame = bgr_frame.copy()

        if not result.hand_landmarks:
            return landmarks_out, annotated_frame

        for hand_landmarks, handedness_list in zip(
            result.hand_landmarks, result.handedness
        ):
            hand_label = handedness_list[0].category_name  # "Left" or "Right"

            # Apply hand filter
            if self.hand_filter != "both" and hand_label.lower() != self.hand_filter:
                continue

            # Build normalized landmark list
            lm_list = [
                {"x": lm.x, "y": lm.y, "z": lm.z}
                for lm in hand_landmarks
            ]
            landmarks_out.append({
                "handedness": hand_label,
                "landmarks":  lm_list,
            })

            # Draw skeleton overlay
            proto = landmark_pb2.NormalizedLandmarkList()
            proto.landmark.extend([
                landmark_pb2.NormalizedLandmark(x=lm.x, y=lm.y, z=lm.z)
                for lm in hand_landmarks
            ])
            self._mp_drawing.draw_landmarks(
                annotated_frame,
                proto,
                self._mp_hands.HAND_CONNECTIONS,
                self._mp_drawing.DrawingSpec(color=(0, 255, 0), thickness=2, circle_radius=3),
                self._mp_drawing.DrawingSpec(color=(255, 255, 255), thickness=1),
            )

        return landmarks_out, annotated_frame

    def close(self):
        """Release MediaPipe resources."""
        self.landmarker.close()
