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
        assert "Nothing changed" in page.burn.tooltip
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
