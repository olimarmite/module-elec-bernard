"""The bonus board, reached through the main board running the flasher
firmware (firmware/tool/flasher): the PC plays the main's role on the link.

The flasher's 'f' resets the bonus and bridges both UARTs, but closes after
1.5 s without a byte from the PC; then 'c' opens its console bridge for
good. Nothing may be sent during the first second: Urboot is listening.
"""
import time
from dataclasses import dataclass

from bernard.protocol import bonus_link as link
from bernard.serial_port import open_port

FLASHER_BOOT = 2.5  # s: opening the port resets the main, the flasher starts


@dataclass
class Log:
    text: str


@dataclass
class CardEvent:
    inserted: bool


@dataclass
class Unknown:
    frame: link.Frame


class BonusConsole:
    def __init__(self, path):
        self._port = open_port(path, link.BAUDRATE)
        self._parser = link.Parser()

    def close(self):
        self._port.close()

    def reset(self):
        """Resets the bonus: its boot logs come next."""
        time.sleep(FLASHER_BOOT)
        self._port.reset_input_buffer()
        self._port.write(b"f")

    def poll(self):
        """Events received since the last call (Log, link.MusicState, CardEvent, Unknown)."""
        data = self._port.read(256)
        if b"BONUS FLASH done" in data or b"BONUS FLASH timeout" in data:
            self._port.write(b"c")  # the reset bridge closed: console bridge for good
        events = []
        for frame in self._parser.feed(data):
            self._port.write(bytes([link.ACK]))
            events.append(_event(frame))
        return events

    def send(self, frame_bytes):
        self._port.write(frame_bytes)

    def play(self):
        self.send(link.encode(link.MainFrame.PLAY))

    def pause(self):
        self.send(link.encode(link.MainFrame.PAUSE))

    def next(self):
        self.send(link.encode(link.MainFrame.NEXT))

    def previous(self):
        self.send(link.encode(link.MainFrame.PREV))

    def set_volume(self, level):
        self.send(link.volume(level))


def _event(frame):
    if frame.type == link.BonusFrame.FORWARD:
        return Log(frame.payload.decode("ascii", "replace").rstrip())
    if frame.type == link.BonusFrame.MUSIC_STATE and len(frame.payload) == link.MusicState.LAYOUT.size:
        return link.MusicState.decode(frame.payload)
    if frame.type in (link.BonusFrame.SD_CARD_INSERTED, link.BonusFrame.SD_CARD_REMOVED):
        return CardEvent(frame.type == link.BonusFrame.SD_CARD_INSERTED)
    return Unknown(frame)
