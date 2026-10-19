"""The Music page driven end to end against a real `bernard --json sd session`
subprocess — the exact flow the UI runs, no board and no window needed."""
import asyncio
from types import SimpleNamespace

import pytest

pytest.importorskip("flet")  # the UI extra: uv run --extra ui pytest

from bernard.ui.pages.music import MusicPage  # noqa: E402


class FakeApp:
    """Just enough App for a page: tasks run on the test's loop, updates are no-ops."""

    def __init__(self):
        self.tasks = []
        self.busy = None
        self.body = SimpleNamespace(content=None)
        self.page = SimpleNamespace(run_task=self._run_task, services=[], overlay=[])
        self.moods = []

    def activity(self, text, mood="idle"):
        self.moods.append(mood)

    def rest(self):
        self.moods.append("idle")

    def react(self, reaction):
        self.moods.append(reaction)

    def _run_task(self, handler):
        self.tasks.append(asyncio.get_running_loop().create_task(handler()))

    def gone(self):
        return False

    def notify(self, text):
        pass

    def show_error(self, title, event, details):
        raise AssertionError(f"the page showed an error dialog: {title} {event}")


def make_page():
    app = FakeApp()
    page = MusicPage(app)
    page.update = lambda: None  # no window: refresh() must not raise
    app.body.content = page  # the page is the one shown
    return app, page


def test_music_page_lists_cards_through_the_session():
    """The real session subprocess: devices arrive, the dropdown is filled, and the
    watch loop's SECOND devices request does not wipe it (the done event is re-armed)."""
    async def go():
        app, page = make_page()
        opened = []

        async def fake_open():
            opened.append(page.disk.value)

        page.open_card = fake_open
        try:
            await page.find_cards()
            await page.find_cards()  # what the watch loop does every 5 s
            assert page.ok is True, "the devices request must complete"
            assert len(page.disk.options) == len(page.disks)
            for option, disk in zip(page.disk.options, page.disks):
                assert option.key == disk["path"]
            if page.disks:
                assert page.disk.value == page.disks[0]["path"]
            assert opened == ([page.disks[0]["path"]] if page.disks else [])
        finally:
            for task in app.tasks:
                task.cancel()

    asyncio.run(go())


def test_music_page_reads_a_card_and_reorders():
    async def go():
        app, page = make_page()

        async def fake_request(payload):
            if payload["cmd"] == "inspect":
                return ([{"event": "state", "name": "card", "directory": True, "count": 2},
                         {"event": "state", "name": "track", "lba": 100, "title": "A", "artist": "X",
                          "duration_ms": 61000},
                         {"event": "state", "name": "track", "lba": 200, "title": "B", "artist": "Y",
                          "duration_ms": 122000}],
                        None, True)
            raise AssertionError(f"unexpected request: {payload}")

        page._request = fake_request
        page.disk.value = "/dev/fake"
        page.disks = [{"path": "/dev/fake", "model": "Reader", "size": 16 * 10**9}]
        await page.open_card()
        assert [t["title"] for t in page.tracks] == ["A", "B"]
        assert page.count.value == "2 songs · 3:03 on the card"
        assert page.burn.disabled is True  # read, nothing changed: nothing to write
        assert page.burn_reason.value.startswith("Nothing changed")  # said under the button
        assert "busy" in page.app.moods  # the eyes think while the card is read
        # drag B above A (the list's reorder event): B first
        page._reorder(SimpleNamespace(old_index=1, new_index=0))
        assert [t["title"] for t in page.tracks] == ["B", "A"]
        page._move(0, 1)  # the keyboard's Move down: back as on the card, nothing to write
        assert page.burn.disabled is True
        page._move(1, 0)
        assert page.burn.disabled is False and page.disk_name() == "/dev/fake  Reader  16.0 GB"
        # the burn plan follows the shown order
        page.tracks.append(dict(kind="file", path="/music/new.mp3"))
        plan = [{"kind": "card", "lba": t["lba"]} if t["kind"] == "card" else {"kind": "file", "path": t["path"]}
                for t in page.tracks]
        assert plan == [{"kind": "card", "lba": 200}, {"kind": "card", "lba": 100},
                        {"kind": "file", "path": "/music/new.mp3"}]
        assert page.on_card.get("directory") is True
        assert page.card_info.value == "/dev/fake · 2 songs on it"

    asyncio.run(go())


FAKE_TAGS = """
import json, sys
print(json.dumps({"event": "state", "name": "tags", "path": sys.argv[-1], "title": "Pink Moon",
                  "artist": "Nick Drake", "album": "Pink Moon", "source": "Shazam", "duration": 124,
                  "message": "ok"}), flush=True)
print(json.dumps({"event": "done", "ok": True}), flush=True)
"""


def test_a_new_song_is_looked_up_and_its_names_go_to_the_card(monkeypatch):
    """The screen shows what is written: the names found (or typed) go in the burn plan."""
    import sys
    from bernard.ui.pages import music
    from bernard.ui.runner import Run
    calls = []

    def fake_run(args):
        calls.append(args)
        return Run(args, program=[sys.executable, "-c", FAKE_TAGS, *args])

    monkeypatch.setattr(music, "Run", fake_run)

    async def go():
        app, page = make_page()
        page.disk.value = "/dev/fake"
        page.on_card = {"directory": True, "count": 1, "lbas": [100], "names": {100: ("A", "X", "")}}
        page.tracks = [dict(kind="card", lba=100, title="A", artist="X", album="", source="card", message="",
                            duration_ms=61000)]
        page._take([SimpleNamespace(path="/music/03_pink_moon.mp3")])
        assert page.tracks[1]["looking"] and page.burn.disabled  # Write waits for the names
        assert page.burn_reason.value == "Looking up 1 song name..."
        for _ in range(100):
            await asyncio.sleep(0.05)
            if not page.tracks[1].get("looking"):
                break
        assert calls[0][:3] == ["sd", "tags", "--auto"] and calls[0][-1] == "/music/03_pink_moon.mp3"
        song = page.tracks[1]
        assert (song["title"], song["artist"], song["source"]) == ("Pink Moon", "Nick Drake", "Shazam")
        assert page._plan() == [{"kind": "card", "lba": 100},
                                {"kind": "file", "path": "/music/03_pink_moon.mp3",
                                 "meta": {"title": "Pink Moon", "artist": "Nick Drake", "album": "Pink Moon",
                                          "source": "Shazam"}}]
        assert page.burn.disabled is False
        for task in app.tasks:
            task.cancel()

    asyncio.run(go())


def test_renaming_a_song_on_the_card_is_a_change():
    async def go():
        app, page = make_page()
        page.disk.value = "/dev/fake"
        page.on_card = {"directory": True, "count": 1, "lbas": [100], "names": {100: ("track01", "", "")}}
        page.tracks = [dict(kind="card", lba=100, title="track01", artist="", album="", source="card", message="",
                            duration_ms=61000)]
        page.rebuild()
        assert page.burn.disabled is True and not page.changed()
        page.set_names(0, {"title": "Clair de lune", "artist": "Claude Debussy", "album": ""})
        assert page.changed() and page.burn.disabled is False
        assert page._plan()[0]["meta"]["source"] == "edited"
        page.set_names(0, {"title": "  ", "artist": "x"})  # no title: refused, nothing changes
        assert page.tracks[0]["title"] == "Clair de lune"
        for task in app.tasks:
            task.cancel()

    asyncio.run(go())
