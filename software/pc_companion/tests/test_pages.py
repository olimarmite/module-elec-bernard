"""The connection and the pages without a window: their logic, against the CLI's real words."""
import asyncio
import sys
from types import SimpleNamespace

import pytest

pytest.importorskip("flet")  # the UI extra: uv run --extra ui pytest

from bernard import cli  # noqa: E402
from bernard.boards import flasher  # noqa: E402
from bernard.events import Emitter  # noqa: E402
from bernard.ui import connection as connection_module  # noqa: E402
from bernard.ui.connection import CONNECTING, OFF, ON, Connection  # noqa: E402
from bernard.ui.pages.logs import LogsPage  # noqa: E402
from bernard.ui.pages.player import PlayerPage  # noqa: E402
from bernard.ui.pages.update import PLANS, UpdatePage  # noqa: E402


class FakeApp:
    def __init__(self):
        self.busy = None
        self.port = "/dev/ttyUSB0"
        self.body = SimpleNamespace(content=None)
        self.page = SimpleNamespace(run_task=lambda handler, *args: None)
        self.moods = []

        self.stoppable = False
        self.heard = []
        self.states = []
        self.sent = []
        self.connection = SimpleNamespace(paused=False, state=OFF, send=self._send)
        self.one_at_a_time = False
        self.status_line = ""

    async def _send(self, command):
        self.sent.append(command)

    def port_reason(self):
        return f"Wait: {self.busy.lower()}." if self.busy and not self.stoppable else None

    def interruptible(self):
        return bool(self.busy and self.stoppable)

    def hear(self, event):
        self.heard.append(event)

    def on_robot_state(self, event):
        self.states.append(event)

    def connection_changed(self, state):
        self.states.append(state)

    # the port lock, as App has it
    async def take_port(self, title, stop=None, holder=None):
        self.busy = title
        return True, None

    def release(self):
        self.busy = None

    def show_error(self, title, event, details):
        raise AssertionError(f"error dialog: {title} {event}")

    def activity(self, text, mood="idle"):
        self.moods.append(mood)
        self.status_line = text

    def set_one_at_a_time(self, on):
        self.one_at_a_time = on
        self.sent.append(f"one-at-a-time {'on' if on else 'off'}")

    def react(self, reaction):
        self.moods.append(reaction)

    def rest(self):
        self.moods.append("idle")

    def gone(self):
        return False


def flash_steps(board, monkeypatch):
    """The progress steps `bernard flash <board>` really emits, nothing run."""
    monkeypatch.setattr(flasher, "_run", lambda command: None)
    monkeypatch.setattr(flasher, "flash_bonus", lambda port, hex_path, trace=None: None)
    monkeypatch.setattr(cli.os.path, "exists", lambda path: True)
    events = []
    emit = Emitter(json_mode=True, out=SimpleNamespace(write=lambda line: events.append(line), flush=lambda: None))
    args = SimpleNamespace(port="/dev/x", json=True, board=board, hex=None, keep_flasher=False)
    cli.flash(args, emit)
    import json
    return [json.loads(line)["step"] for line in events if '"progress"' in line]


@pytest.mark.parametrize("board", ["bonus", "main"])
def test_update_steps_follow_the_cli(board, monkeypatch):
    page = UpdatePage(FakeApp())
    page.choice, page.current = board, 0
    for step in flash_steps(board, monkeypatch):
        page._step_reached(step)
    assert page.current == len(PLANS[board]["steps"]) - 1, "the last step must be reached from the CLI's words"


def test_update_says_why_next_to_the_button():
    """A disabled button shows no tooltip: the reason is written under it."""
    app = FakeApp()
    page = UpdatePage(app)
    assert page.start_button.disabled is False and page.reason.value == ""
    app.busy, app.stoppable = "Connected to Bernard", True  # the connection: paused on demand
    page.port_changed()
    assert page.start_button.disabled is False
    assert page.reason.value == "Bernard disconnects during the update, and connects again after."
    app.busy, app.stoppable = "Writing something that must not be cut", False
    page.port_changed()
    assert page.start_button.disabled is True and page.reason.value.startswith("Wait:")


def test_logs_show_what_the_connection_hears():
    page = LogsPage(FakeApp())
    assert not page.live.visible
    page.connection_changed(ON)
    assert page.live.visible
    page.hear({"event": "log", "source": "bonus", "level": "info", "text": "amp started"})
    assert len(page.view.controls) == 1


def test_logs_filters_and_search():
    page = LogsPage(FakeApp())
    for source, level, text in (("main", "info", "ready"), ("bonus", "info", "amp started"),
                                ("main", "error", "Command timeout"), ("main", "debug", "heat 41 C")):
        page.hear({"event": "log", "source": source, "level": level, "text": text})
    assert len(page.view.controls) == 4 and page.count.value == "4 lines"
    page.chips["bonus"].selected = False
    page._toggle("bonus")
    assert len(page.view.controls) == 3 and page.count.value == "3 of 4 lines"
    page.search.value = "TIMEOUT"
    page._searched()
    assert len(page.view.controls) == 1


def test_player_shows_what_the_robot_says():
    app = FakeApp()
    page = PlayerPage(app)
    page.connection_changed(ON)
    page.robot_state({"name": "music", "status": "playing", "title": "Pink Moon", "artist": "Nick Drake",
                      "album": "Pink Moon", "position": 30, "duration": 124, "player": "spotify", "art": "",
                      "volume": 200})
    assert page.title.value == "Pink Moon" and page.artist.visible and not page.album.visible  # album = title
    assert page.elapsed.value == "0:30" and page.total.value == "2:04"
    assert page.volume.value == 200 and app.moods[-1] == "happy"
    page.dragging = True  # the user holds the slider: the robot's value waits
    page.robot_state({"name": "music", "status": "paused", "title": "Pink Moon", "artist": "Nick Drake",
                      "position": 31, "duration": 124, "player": "spotify", "volume": 10})
    assert page.volume.value == 200 and app.moods[-1] == "idle"
    page.robot_state({"name": "music", "status": "none", "title": "", "artist": "", "position": 0, "duration": 0})
    assert page.title.value == "Nothing playing yet" and page.hint.visible


def test_player_controls_wait_for_the_connection():
    app = FakeApp()
    page = PlayerPage(app)
    assert page.play.disabled and page.volume.disabled
    assert page.title.value == "Bernard is not connected"
    page.connection_changed(ON)
    assert not page.play.disabled
    asyncio.run(page.send("next"))
    assert app.sent == ["next"] and app.moods[-1] == "next"
    app.connection.paused = True  # an update has the port
    page.connection_changed(OFF)
    assert page.title.value == "Paused during the update"


FAKE_MPRIS = """
import json, sys
def out(**e): print(json.dumps(e), flush=True)
out(event="log", level="info", text="Bernard main board ready", source="main")
out(event="state", name="card", inserted=True)
out(event="state", name="music", status="playing", title="Pink Moon", artist="Nick Drake", position=1, duration=124)
out(event="log", level="info", text="amp started", source="bonus")
for line in sys.stdin:  # the commands, until quit
    if line.strip() == "quit":
        break
    out(event="log", level="debug", text="got " + line.strip(), source="main")
out(event="done", ok=True)
"""


def test_one_connection_does_everything(monkeypatch):
    """The robot's states go to the Player, its lines to the Logs, the port is released at the end."""
    real_run = connection_module.Run
    monkeypatch.setattr(connection_module, "Run",
                        lambda args: real_run(args, program=[sys.executable, "-c", FAKE_MPRIS]))
    app = FakeApp()
    link = Connection(app)

    async def go():
        task = asyncio.create_task(link.connect())
        for _ in range(100):
            await asyncio.sleep(0.05)
            if len(app.heard) == 2:
                break
        assert link.state == ON and app.busy == "Connected to Bernard"
        await link.send("next")  # reaches the command
        await link.pause()  # what an update does: returns once stopped
        await task

    asyncio.run(asyncio.wait_for(go(), 15))
    assert [s for s in app.states if isinstance(s, str)] == [CONNECTING, ON, OFF]
    assert [e["name"] for e in app.states if isinstance(e, dict)] == ["card", "music"]
    assert [e["text"] for e in app.heard] == ["Bernard main board ready", "amp started", "got next"]
    assert app.busy is None and link.paused is True  # paused: an update connects it again after


def test_player_shows_the_robots_own_music():
    """The robot plays its SD card: shown above the PC's music, and said under its name."""
    app = FakeApp()
    page = PlayerPage(app)
    page.connection_changed(ON)
    assert not page.robot.visible
    page.robot_state({"name": "robot", "source": "sd", "status": "playing", "title": "Clair de lune",
                      "artist": "Debussy", "position": 151, "duration": 302})
    assert page.robot.visible and page.robot_title.value == "Clair de lune"
    assert page.robot_time.value == "2:31 / 5:02" and abs(page.robot_bar.value - 0.5) < 0.01
    assert app.status_line == "Playing its SD card." and app.moods[-1] == "happy"
    # the PC's player has nothing: the line still says what Bernard plays
    page.robot_state({"name": "music", "status": "none", "title": "", "artist": "", "position": 0, "duration": 0})
    assert app.status_line == "Playing its SD card."
    page.robot_state({"name": "robot", "source": "sd", "status": "none", "title": "Clair de lune",
                      "artist": "Debussy", "position": 151, "duration": 302})
    assert not page.robot.visible  # the robot shows another source again


def test_the_one_at_a_time_switch_goes_to_the_connection():
    app = FakeApp()
    page = PlayerPage(app)
    assert page.pause_switch.value is False  # off by default: a video and the SD card may play together
    page.pause_switch.value = True
    page.pause_switch.on_change(None)
    assert app.one_at_a_time is True and app.sent[-1] == "one-at-a-time on"


def test_the_sd_card_buttons_drive_the_robot():
    app = FakeApp()
    page = PlayerPage(app)
    page.connection_changed(ON)
    page.robot_state({"name": "robot", "source": "sd", "status": "paused", "title": "Clair de lune",
                      "artist": "Debussy", "position": 10, "duration": 302})
    assert page.robot_play.tooltip == "Play the SD card"
    asyncio.run(page.send_sd("playpause"))
    asyncio.run(page.send_sd("next"))
    assert app.sent[-2:] == ["sd playpause", "sd next"] and app.moods[-1] == "next"
