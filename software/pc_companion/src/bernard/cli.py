"""`bernard` command line."""
import argparse
import os
import select
import sys
import time

from bernard.boards import flasher
from bernard.boards.bonus import BonusConsole, CardEvent, Log, Unknown
from bernard.protocol.bonus_link import MusicState

CONSOLE_HELP = "play | pause | next | prev | vol N (0..255) | quit"


def console_bonus(args):
    """Resets the bonus, prints its logs and events, sends the typed commands."""
    console = BonusConsole(args.port)
    start = time.time()
    last_state = None
    console.reset()
    print(f"bonus console ({CONSOLE_HELP})", flush=True)
    try:
        while True:
            for event in console.poll():
                text = _describe(event, last_state, args.positions)
                if isinstance(event, MusicState):
                    last_state = (event.status, event.title)
                if text:
                    print(f"{time.time() - start:7.2f} {text}", flush=True)
            if select.select([sys.stdin], [], [], 0)[0]:
                line = sys.stdin.readline()
                if not line or line.strip() == "quit":
                    return
                _command(console, line.split())
    finally:
        console.close()


def _describe(event, last_state, positions):
    if isinstance(event, Log):
        return event.text
    if isinstance(event, MusicState):
        if not positions and (event.status, event.title) == last_state:
            return None
        return f"{event.status.name} {event.artist} - {event.title} {event.position}/{event.duration} s"
    if isinstance(event, CardEvent):
        return "SD card inserted" if event.inserted else "SD card removed"
    if isinstance(event, Unknown):
        return f"frame 0x{event.frame.type:02X} {event.frame.payload.hex()}"
    return None


def _command(console, words):
    actions = {"play": console.play, "pause": console.pause, "next": console.next, "prev": console.previous}
    if words and words[0] in actions and len(words) == 1:
        actions[words[0]]()
    elif len(words) == 2 and words[0] == "vol" and words[1].isdigit() and int(words[1]) <= 255:
        console.set_volume(int(words[1]))
    elif words:
        print(f"? {CONSOLE_HELP}", flush=True)


def flash(args):
    if not os.path.exists(args.port):
        sys.exit(f"{args.port} not found: is the main board plugged in? (--port)")
    try:
        if args.board == "main":
            if args.hex is None:
                flasher.build("main_pcb")
            flasher.flash_main(args.port, args.hex or flasher.MAIN_HEX)
        else:
            flasher.update_bonus(args.port, args.hex, args.keep_flasher, log=lambda text: print(f"==> {text}", flush=True))
    except flasher.FlashError as error:
        sys.exit(f"flash: {error}")


def main():
    parser = argparse.ArgumentParser(prog="bernard", description="Bernard robot companion")
    parser.add_argument("--port", default="/dev/ttyUSB0", help="the main board's USB port")
    commands = parser.add_subparsers(dest="command", required=True)

    console = commands.add_parser("console", help="board consoles")
    boards = console.add_subparsers(dest="board", required=True)
    bonus = boards.add_parser(
        "bonus",
        help="the bonus board through the flasher (`flash bonus --keep-flasher` first)")
    bonus.add_argument("--positions", action="store_true", help="print the music state every second")
    bonus.set_defaults(run=console_bonus)

    flash_parser = commands.add_parser("flash", help="build and flash a board")
    flash_boards = flash_parser.add_subparsers(dest="board", required=True)
    flash_main = flash_boards.add_parser("main", help="the main board")
    flash_main.add_argument("--hex", help="flash this file instead of building")
    flash_main.set_defaults(run=flash)
    flash_bonus = flash_boards.add_parser(
        "bonus", help="the bonus board, through the main (its firmware is put back after)")
    flash_bonus.add_argument("--hex", help="flash this file instead of building")
    flash_bonus.add_argument("--keep-flasher", action="store_true",
                             help="leave the flasher on the main (for `console bonus`)")
    flash_bonus.set_defaults(run=flash)

    args = parser.parse_args()
    try:
        args.run(args)
    except KeyboardInterrupt:
        pass
