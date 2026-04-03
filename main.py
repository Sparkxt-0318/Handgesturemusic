#!/usr/bin/env python3
# main.py
# Entry point for the Hand Gesture MIDI Controller.
# Runs the extractor → mapper → sender pipeline at ~30 fps.
#
# Usage:
#   python main.py
#   python main.py --camera 1 --hand both --smooth 0.2 --midi-port "IAC Driver Bus 1"
#   python main.py --debug

import argparse
import sys
import time

import cv2

import config
from extractor    import HandExtractor
from mapper       import GestureMapper
from midi_sender  import MidiSender


# ---------------------------------------------------------------------------
# Overlay rendering helpers
# ---------------------------------------------------------------------------

def _draw_cc_overlay(frame, cc_dict: dict, hand_detected: bool) -> None:
    """
    Draw a semi-transparent info panel in the top-left corner of the frame
    showing current CC values and hand-detection status.
    """
    h, w = frame.shape[:2]
    panel_w, panel_h = 260, 30 + len(cc_dict) * 22 + 30
    overlay = frame.copy()
    cv2.rectangle(overlay, (8, 8), (8 + panel_w, 8 + panel_h), (20, 20, 20), -1)
    cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)

    status_color = (0, 220, 0) if hand_detected else (0, 80, 220)
    status_text  = "HAND DETECTED" if hand_detected else "NO HAND"
    cv2.putText(frame, status_text, (18, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, status_color, 1, cv2.LINE_AA)

    cc_labels = {
        config.CC_WRIST_Y:     "CC01 Wrist Y      (Mod)",
        config.CC_WRIST_Y_ALT: "CC07 Wrist Y      (Vol)",
        config.CC_PINCH:       "CC74 Pinch Dist   (Filter)",
        config.CC_OPENNESS:    "CC91 Openness     (Reverb)",
        config.CC_INDEX_X:     "CC10 Index X      (Pan)",
    }

    y = 52
    for cc, value in sorted(cc_dict.items()):
        label = cc_labels.get(cc, f"CC{cc:03d}")
        bar_len = int(value / 127 * 120)
        cv2.rectangle(frame, (18, y - 12), (18 + bar_len, y - 2), (0, 180, 255), -1)
        cv2.putText(
            frame, f"{label}: {value:3d}", (18, y + 8),
            cv2.FONT_HERSHEY_SIMPLEX, 0.38, (230, 230, 230), 1, cv2.LINE_AA,
        )
        y += 22

    cv2.putText(frame, "Press Q to quit", (18, y + 14),
                cv2.FONT_HERSHEY_SIMPLEX, 0.38, (160, 160, 160), 1, cv2.LINE_AA)


def _draw_gesture_guide(frame) -> None:
    """
    Draw a gesture cheat sheet panel in the top-right corner of the frame.
    """
    h, w = frame.shape[:2]

    gestures = [
        ("GESTURE GUIDE",          "",           (255, 200, 0)),
        ("RIGHT HAND",             "",           (100, 220, 255)),
        (" Wrist up/down",         "Volume/Mod", (200, 200, 200)),
        (" Pinch open/close",      "Filter Cut", (200, 200, 200)),
        (" Hand open/close",       "Reverb",     (200, 200, 200)),
        (" Full pinch (trigger)",  "Note C4",    (200, 200, 200)),
        ("LEFT HAND",              "",           (100, 255, 180)),
        (" Index left/right",      "Pan/LFO",    (200, 200, 200)),
    ]

    line_h   = 20
    pad      = 10
    panel_h  = pad * 2 + len(gestures) * line_h
    panel_w  = 230
    x0       = w - panel_w - 8
    y0       = 8

    overlay = frame.copy()
    cv2.rectangle(overlay, (x0, y0), (x0 + panel_w, y0 + panel_h), (20, 20, 20), -1)
    cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)

    for i, (label, value, color) in enumerate(gestures):
        ty = y0 + pad + i * line_h + 12
        cv2.putText(frame, label, (x0 + 8, ty),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.38, color, 1, cv2.LINE_AA)
        if value:
            cv2.putText(frame, value, (x0 + panel_w - 80, ty),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.38, (255, 180, 0), 1, cv2.LINE_AA)


# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Hand Gesture MIDI Controller for Logic Pro X",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--camera", type=int, default=config.DEFAULT_CAMERA_INDEX,
        help="Webcam device index (0 = built-in, 1 = first external, …)",
    )
    parser.add_argument(
        "--hand", choices=["left", "right", "both"],
        default=config.DEFAULT_HAND,
        help="Which hand(s) to track",
    )
    parser.add_argument(
        "--smooth", type=float, default=config.DEFAULT_SMOOTH_ALPHA,
        metavar="ALPHA",
        help="Smoothing alpha [0=frozen, 1=raw]. Lower = less jitter.",
    )
    parser.add_argument(
        "--midi-port", type=str, default=config.DEFAULT_MIDI_PORT,
        help="MIDI output port name (substring match against available ports)",
    )
    parser.add_argument(
        "--debug", action="store_true",
        help="Print raw landmark coordinates and CC values each frame",
    )
    parser.add_argument(
        "--model", type=str, default=config.MODEL_PATH,
        help="Path to hand_landmarker.task model file",
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def main() -> None:
    args = parse_args()

    # -- Camera setup --------------------------------------------------------
    print(f"[main] Opening camera {args.camera} …")
    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        print(f"[ERROR] Cannot open camera index {args.camera}. "
              "Try a different --camera value.", file=sys.stderr)
        sys.exit(1)
    cap.set(cv2.CAP_PROP_FPS, config.TARGET_FPS)

    # -- Component init -------------------------------------------------------
    print(f"[main] Loading hand landmark model: {args.model}")
    extractor = HandExtractor(hand_filter=args.hand, model_path=args.model)

    mapper    = GestureMapper(smooth_alpha=args.smooth)
    sender    = MidiSender(port_name=args.midi_port)

    print(f"[main] MIDI port: {sender.port_info}")
    print(f"[main] Hand filter: {args.hand}  |  Smooth alpha: {args.smooth}")
    print(f"[main] Press Q in the video window (or Ctrl-C here) to quit.\n")

    frame_duration = 1.0 / config.TARGET_FPS
    pinch_on = False   # track note state for clean note-off

    try:
        while True:
            t_start = time.monotonic()

            ret, frame = cap.read()
            if not ret:
                print("[WARNING] Dropped frame — camera read failed.")
                continue

            # Flip horizontally so left/right feel mirrored (like a mirror)
            frame = cv2.flip(frame, 1)

            # -- Extraction --------------------------------------------------
            hand_data, annotated = extractor.process(frame)

            # -- Mapping -----------------------------------------------------
            cc_dict, pinch_triggered = mapper.compute_cc_values(hand_data)

            # -- MIDI send ---------------------------------------------------
            sender.send_cc(cc_dict)

            # Handle pinch note: note-on on trigger, note-off when released
            if pinch_triggered and not pinch_on:
                sender.send_note_on()
                pinch_on = True
            elif pinch_on and not pinch_triggered:
                # Check if pinch has been released (CC_PINCH back above threshold)
                pinch_val = cc_dict.get(config.CC_PINCH, 127)
                if pinch_val > int(config.PINCH_THRESHOLD / 0.8 * 127):
                    sender.send_note_off()
                    pinch_on = False

            # -- Debug output ------------------------------------------------
            if args.debug:
                debug = mapper.get_debug_info(hand_data)
                print(f"[DEBUG] hands={len(hand_data)}  raw={debug}  cc={cc_dict}")

            # -- Display -----------------------------------------------------
            hand_detected = len(hand_data) > 0
            _draw_cc_overlay(annotated, cc_dict, hand_detected)
            _draw_gesture_guide(annotated)
            cv2.imshow(config.WINDOW_TITLE, annotated)

            # Q key or window close → quit
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q") or key == ord("Q"):
                break
            # Also quit if the window was closed via the OS close button
            if cv2.getWindowProperty(config.WINDOW_TITLE, cv2.WND_PROP_VISIBLE) < 1:
                break

            # -- Frame pacing ------------------------------------------------
            elapsed = time.monotonic() - t_start
            sleep_t = frame_duration - elapsed
            if sleep_t > 0:
                time.sleep(sleep_t)

    except KeyboardInterrupt:
        print("\n[main] Interrupted by user.")
    finally:
        # Clean shutdown
        if pinch_on:
            sender.send_note_off()
        cap.release()
        extractor.close()
        sender.close()
        cv2.destroyAllWindows()
        print("[main] Shutdown complete.")


if __name__ == "__main__":
    main()
