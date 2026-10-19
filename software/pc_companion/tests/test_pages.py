"""The Update, Logs and Player pages without a window: their logic, against the CLI's real words."""
import asyncio
from types import SimpleNamespace

import pytest

pytest.importorskip("flet")  # the UI extra: uv run --extra ui pytest

from bernard import cli  # noqa: E402
from bernard.boards import flasher  # noqa: E402
from bernard.events import Emitter  # noqa: E402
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
        self.through = []

    def port_reason(self):
        return f"Wait: {self.busy.lower()}." if self.busy and not self.stoppable else None

    def interruptible(self):
        return bool(self.busy and self.stoppable)

    def hear(self, event):
        self.heard.append(event)

    def logs_through(self, who):
        self.through.append(who)

    def activity(self, text, mood="idle"):
        self.moods.append(mood)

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
    app.busy, app.stoppable = "Showing the music on Bernard", True  # the mirror: stopped on demand
    page.port_changed()
    assert page.start_button.disabled is False
    assert page.reason.value == "Showing the music on Bernard stops during the update."
    app.busy, app.stoppable = "Writing something that must not be cut", False
    page.port_changed()
    assert page.start_button.disabled is True and page.reason.value.startswith("Wait:")


def test_logs_live_through_the_player():
    page = LogsPage(FakeApp())
    page.live_through("the Player")
    assert page.listen.visible is False and page.live.visible
    page.hear({"event": "log", "source": "bonus", "level": "info", "text": "amp started"})
    assert len(page.view.controls) == 1
    page.live_through(None)
    assert page.listen.visible and not page.live.visible


def test_logs_filters_and_search():
    page = LogsPage(FakeApp())
    for source, level, text in (("main", "info", "ready"), ("bonus", "info", "amp started"),
                                ("main", "error", "Command timeout"), ("main", "debug", "heat 41 C")):
        page._append({"event": "log", "source": source, "level": level, "text": text})
    assert len(page.view.controls) == 4 and page.count.value == "4 lines"
    page.chips["bonus"].selected = False
    page._toggle("bonus")
    assert len(page.view.controls) == 3 and page.count.value == "3 of 4 lines"
    page.search.value = "TIMEOUT"
    page._searched()
    assert len(page.view.controls) == 1


def test_player_shows_what_the_command_says():
    app = FakeApp()
    page = PlayerPage(app)
    page._state({"name": "music", "status": "playing", "title": "Pink Moon", "artist": "Nick Drake",
                 "album": "Pink Moon", "position": 30, "duration": 124, "player": "spotify", "art": "",
                 "volume": 200})
    assert page.title.value == "Pink Moon" and page.artist.visible and not page.album.visible  # album = title
    assert page.elapsed.value == "0:30" and page.total.value == "2:04"
    assert page.volume.value == 200 and app.moods[-1] == "happy"
    page.dragging = True  # the user holds the slider: the robot's value waits
    page._state({"name": "music", "status": "paused", "title": "Pink Moon", "artist": "Nick Drake",
                 "position": 31, "duration": 124, "player": "spotify", "volume": 10})
    assert page.volume.value == 200 and app.moods[-1] == "idle"
    page._state({"name": "music", "status": "none", "title": "", "artist": "", "position": 0, "duration": 0})
    assert page.title.value == "Nothing playing yet" and page.hint.visible


def test_player_controls_wait_for_the_mirror():
    page = PlayerPage(FakeApp())
    assert page.play.disabled and page.volume.disabled
    assert page.controls_row.tooltip == "Press Show on Bernard first"
    asyncio.run(page.send("next"))  # nothing running: nothing sent, no error
