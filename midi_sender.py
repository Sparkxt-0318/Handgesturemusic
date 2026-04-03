# midi_sender.py
# Sends MIDI Control Change (and note) messages via rtmidi.
# Targets the macOS IAC Driver Bus so Logic Pro X receives them as
# a virtual MIDI device — no extra apps required.

import rtmidi
import config


class MidiSender:
    """
    Wraps an rtmidi output port and provides helper methods for sending
    Control Change and Note On/Off messages.

    Port selection priority:
        1. Connect to a port whose name contains `port_name` (e.g. "IAC Driver Bus 1")
        2. If not found, open a virtual output port named `port_name`.
           (Virtual ports are visible to DAWs on the same machine.)
    """

    def __init__(self, port_name: str = config.DEFAULT_MIDI_PORT):
        self.port_name = port_name
        self._out = rtmidi.MidiOut()
        self._last_cc: dict[int, int] = {}   # suppress duplicate messages
        self._connected_port: str | None = None
        self._open_port(port_name)

    # ------------------------------------------------------------------
    # Port management
    # ------------------------------------------------------------------

    def _open_port(self, port_name: str) -> None:
        available = self._out.get_ports()
        print(f"[MidiSender] Available MIDI output ports: {available}")

        # Try to find a matching port by substring
        for idx, name in enumerate(available):
            if port_name.lower() in name.lower():
                self._out.open_port(idx)
                self._connected_port = name
                print(f"[MidiSender] Connected to existing port: '{name}'")
                return

        # Fall back to virtual port
        self._out.open_virtual_port(port_name)
        self._connected_port = port_name
        print(
            f"[MidiSender] IAC port '{port_name}' not found. "
            f"Opened virtual port '{port_name}' instead.\n"
            f"  → Make sure IAC Driver is enabled in macOS Audio MIDI Setup."
        )

    def close(self) -> None:
        """Close the MIDI port and release resources."""
        self._out.close_port()
        del self._out

    # ------------------------------------------------------------------
    # Sending helpers
    # ------------------------------------------------------------------

    def send_cc(self, cc_dict: dict, channel: int = config.MIDI_CHANNEL) -> None:
        """
        Send a batch of Control Change messages.

        Args:
            cc_dict:  {CC_number (int): value 0–127 (int)}
            channel:  MIDI channel (1-indexed).
        """
        ch = (channel - 1) & 0x0F                 # convert to 0-indexed
        status = 0xB0 | ch                         # CC status byte

        for cc_num, value in cc_dict.items():
            value = max(0, min(127, int(value)))   # clamp
            if self._last_cc.get(cc_num) == value:
                continue                           # skip if unchanged
            self._out.send_message([status, cc_num & 0x7F, value])
            self._last_cc[cc_num] = value

    def send_note_on(
        self,
        note:     int = config.PINCH_NOTE,
        velocity: int = config.PINCH_VELOCITY,
        channel:  int = config.MIDI_CHANNEL,
    ) -> None:
        """Send a MIDI Note On message."""
        ch     = (channel - 1) & 0x0F
        status = 0x90 | ch
        self._out.send_message([status, note & 0x7F, velocity & 0x7F])

    def send_note_off(
        self,
        note:    int = config.PINCH_NOTE,
        channel: int = config.MIDI_CHANNEL,
    ) -> None:
        """Send a MIDI Note Off message (velocity 0)."""
        ch     = (channel - 1) & 0x0F
        status = 0x80 | ch
        self._out.send_message([status, note & 0x7F, 0])

    @property
    def port_info(self) -> str:
        return self._connected_port or "unknown"
