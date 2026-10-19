"""Main <-> bonus board link.

Mirror of firmware/bonus_pcb/includes/bonus_link_protocol.h (and its twin
firmware/main_pcb/lib/includes/bonus_link.h): change them together.

    frame: SOF | type | len | payload[len]

Bonus -> main frames are ACKed (one byte, outside any frame); main -> bonus
commands are not (the bonus answers with a MUSIC_STATE).
"""
import struct
from dataclasses import dataclass
from enum import IntEnum

BAUDRATE = 250000
SOF = 0xA5
ACK = 0x06
MAX_PAYLOAD = 140


class BonusFrame(IntEnum):  # bonus -> main
    FORWARD = 0x01  # console text
    SD_CARD_INSERTED = 0x02
    MUSIC_STATE = 0x03
    SD_CARD_REMOVED = 0x04


class MainFrame(IntEnum):  # main -> bonus
    FORWARD = 0x81
    PLAY = 0x82
    PAUSE = 0x83
    NEXT = 0x84
    PREV = 0x85
    VOLUME = 0x86  # uint8_t, 0 = mute .. 255 = loudest


class MusicStatus(IntEnum):
    NO_MEDIA = 0
    PLAYING = 1
    PAUSED = 2


@dataclass
class Frame:
    type: int
    payload: bytes


@dataclass
class MusicState:
    """bonus_music_state_t: packed, little endian"""
    status: MusicStatus
    position: int  # s
    duration: int  # s
    title: str
    artist: str

    LAYOUT = struct.Struct("<BHH64s64s")

    @classmethod
    def decode(cls, payload):
        status, position, duration, title, artist = cls.LAYOUT.unpack(payload)
        return cls(MusicStatus(status), position, duration, _text(title), _text(artist))


def _text(field):
    return field.split(b"\0")[0].decode("ascii", "replace")


def encode(frame_type, payload=b""):
    if len(payload) > MAX_PAYLOAD:
        raise ValueError(f"payload of {len(payload)} bytes, {MAX_PAYLOAD} at most")
    return bytes([SOF, frame_type, len(payload)]) + payload


def volume(level):
    if not 0 <= level <= 255:
        raise ValueError("volume: 0..255")
    return encode(MainFrame.VOLUME, bytes([level]))


class Parser:
    """Bytes in, frames out. Bytes outside a frame are skipped."""

    def __init__(self):
        self._buffer = bytearray()

    def feed(self, data):
        self._buffer += data
        frames = []
        while True:
            start = self._buffer.find(SOF)
            if start < 0:
                self._buffer.clear()
                return frames
            del self._buffer[:start]
            if len(self._buffer) < 3 or len(self._buffer) < 3 + self._buffer[2]:
                return frames
            length = self._buffer[2]
            frames.append(Frame(self._buffer[1], bytes(self._buffer[3:3 + length])))
            del self._buffer[:3 + length]
