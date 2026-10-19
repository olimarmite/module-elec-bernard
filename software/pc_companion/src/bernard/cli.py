"""`bernard` command line."""
import argparse
import os
import select
import sys

from bernard.boards import flasher
from bernard.boards.bonus import BonusConsole, CardEvent, Log, Unknown
from bernard.events import Emitter
from bernard.protocol.bonus_link import MusicState
from bernard.serial_port import usb_ports

CONSOLE_HELP = "play | pause | next | prev | vol N (0..255) | quit"


def console_bonus(args, emit):
    """Resets the bonus, reports its logs and events, sends the commands read on stdin."""
    console = BonusConsole(args.port)
    last_state = None
    console.reset()
    emit.log(f"bonus console ({CONSOLE_HELP})")
    try:
        while True:
            for event in console.poll():
                if isinstance(event, Log):
                    emit.log(event.text, source="bonus")
                elif isinstance(event, MusicState):
                    key = (event.status, event.title)
                    if args.positions or args.json or key != last_state:
                        emit.state("music", f"{event.status.name} {event.artist} - {event.title} "
                                            f"{event.position}/{event.duration} s",
                                   status=event.status.name.lower(), title=event.title, artist=event.artist,
                                   position=event.position, duration=event.duration)
                    last_state = key
                elif isinstance(event, CardEvent):
                    emit.state("card", "SD card inserted" if event.inserted else "SD card removed",
                               inserted=event.inserted)
                elif isinstance(event, Unknown):
                    emit.log(f"frame 0x{event.frame.type:02X} {event.frame.payload.hex()}", level="debug")
            if select.select([sys.stdin], [], [], 0)[0]:
                line = sys.stdin.readline()
                if not line or line.strip() == "quit":
                    return
                if not _command(console, line.split()):
                    emit.error(f"unknown command: {line.strip()}", hint=CONSOLE_HELP)
    finally:
        console.close()


def _command(console, words):
    actions = {"play": console.play, "pause": console.pause, "next": console.next, "prev": console.previous}
    if words and words[0] in actions and len(words) == 1:
        actions[words[0]]()
    elif len(words) == 2 and words[0] == "vol" and words[1].isdigit() and int(words[1]) <= 255:
        console.set_volume(int(words[1]))
    elif words:
        return False
    return True


def flash(args, emit):
    if not os.path.exists(args.port):
        raise flasher.FlashError(f"{args.port} not found", "is the main board plugged in? (--port)")
    if args.json:
        flasher.TOOL_OUTPUT = sys.stderr
    if args.board == "main":
        if args.hex is None:
            emit.progress(0, "building the main firmware")
            flasher.build("main_pcb")
        emit.progress(50, "flashing the main board")
        flasher.flash_main(args.port, args.hex or flasher.MAIN_HEX)
    else:
        steps = iter(range(0, 100, 20))
        flasher.update_bonus(args.port, args.hex, args.keep_flasher,
                             log=lambda text: emit.progress(next(steps, 90), text))
    emit.progress(100, "done")


def ports(args, emit):
    """The USB serial ports, the robot's first (its CH340): what --port takes."""
    found = usb_ports()
    for port in found:
        emit.state("port", f"{port['path']}  {port['description']}" + ("  (the robot?)" if port["robot"] else ""),
                   **port)
    if not found:
        emit.log("no USB serial port: is the robot plugged in?")


def ui(args, emit):
    try:
        from bernard.ui.app import run
    except ImportError:
        raise SystemExit("the UI needs Flet: uv run --extra ui bernard ui")
    run(args.port)


def main_board(argv):
    from bernard.boards import main as board
    return board.main(argv)


def sd(argv):
    from bernard.features import sdcard  # its imports stay out of the other commands
    sdcard.main(argv)


def _split_globals(argv):
    """(command, --json, --port, the command's own arguments): the global options
    may come in any order before the command (`bernard --port X --json main monitor`)."""
    json_mode, port, i = False, None, 0
    while i < len(argv):
        if argv[i] == "--json":
            json_mode = True
        elif argv[i] == "--port" and i + 1 < len(argv):
            port = argv[i + 1]
            i += 1
        elif argv[i].startswith("--port="):
            port = argv[i].split("=", 1)[1]
        else:
            break
        i += 1
    if i == len(argv):
        return None, json_mode, port, []
    return argv[i], json_mode, port, argv[i + 1:]


def main():
    parser =argparse.ArgumentParser(prog="bernard", description="Bernard robot companion")
    parser.add_argument("--port", default="/dev/ttyUSB0", help="the main board's USB port")
    parser.add_argument("--json", action="store_true",
                        help="one JSON event per line on stdout (for the UI, see bernard/events.py)")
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

    commands.add_parser("ports", help="list the USB serial ports (the robot's first)").set_defaults(run=ports)
    commands.add_parser("sd", help="prepare and burn the SD card (bernard sd --help)")
    commands.add_parser("ui", help="the desktop app (uv run --extra ui bernard ui)").set_defaults(run=ui)
    commands.add_parser("main", help="the main board: shell, ping, media, monitor, mpris, radar (bernard main --help)")

    # these have their own options, passed as they are, after the global ones
    command, json_mode, port, rest = _split_globals(sys.argv[1:])
    if command == "sd":  # no port: the card is on the PC
        return sd(["--json"] * json_mode + rest)
    if command == "main":
        return sys.exit(main_board(["--json"] * json_mode + ["--port", port] * (port is not None) + rest))
    args = parser.parse_args()
    emit = Emitter(args.json)
    ok = True
    try:
        args.run(args, emit)
    except flasher.FlashError as error:
        emit.error(error.args[0], *(error.args[1:2]))
        ok = False
    except KeyboardInterrupt:
        pass
    emit.done(ok)
    sys.exit(0 if ok else 1)
