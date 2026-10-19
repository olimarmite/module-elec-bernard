"""Music page: what is on the robot's SD card, and what to put on it.

The TUI's flow: pick the card, the app reads its tracks, you add / remove /
reorder, then burn. Everything goes through ONE `bernard --json sd session`
process: sudo asks for the password once per session, when the card is first
read — never while merely looking for one."""
import asyncio
import json

import flet as ft

from bernard.ui.runner import Run


class MusicPage(ft.Column):
    def __init__(self, app):
        super().__init__(spacing=16, expand=True)
        self.app = app
        self.session = None  # the card session: one process, one sudo prompt
        self.busy = False    # a request is in flight
        self.ok = None
        self.tracks = []  # the plan, in order: card tracks and new files
        self.disks = []
        self.on_card = {}  # the last inspect: directory, count
        self._card_bodies = {}  # the row containers, for the drop highlight
        self._done = asyncio.Event()
        self._states, self._error = [], None
        self.picker = ft.FilePicker(on_result=self.files_chosen)
        app.page.services.append(self.picker)  # a service control in Flet 1.0
        self.app.page.run_task(self._watch_cards)
        self.add_files = ft.OutlinedButton(
            "Add music", icon=ft.Icons.LIBRARY_MUSIC, tooltip="Choose audio files to add",
            on_click=lambda e: self.app.page.run_task(self.pick))
        self.list = ft.ListView(spacing=0, expand=True)
        self.disk = ft.Dropdown(label="SD card", options=[], expand=True,
                                hint_text="Put the card in the reader",
                                on_select=lambda e: self.app.page.run_task(self.open_card))
        self.find = ft.OutlinedButton("Find the card", icon=ft.Icons.SEARCH,
                                      tooltip="Look for the card again",
                                      on_click=lambda e: self.app.page.run_task(self.find_cards))
        self.burn = ft.FilledButton("Put on the card", icon=ft.Icons.UPLOAD,
                                    disabled=True, on_click=self.confirm)
        self.bar = ft.ProgressBar(visible=False)
        self.step = ft.Text("")
        self.status = ft.Text("")
        self.controls = [
            ft.Text("Music", theme_style=ft.TextThemeStyle.HEADLINE_SMALL),
            ft.Text("Pick the card, then add, remove or reorder its tracks."),
            ft.Row([self.disk, self.find], spacing=8),
            self.add_files,
            self.list,
            self.burn,
            self.bar,
            self.step,
            self.status,
        ]

    def refresh(self):
        """Update only when this page is the one shown: patches for detached controls
        are dropped by the client ("unknown control"), and there is nothing to see anyway."""
        if self.app.body.content is self:
            self.update()

    # ---- the files

    async def pick(self, e=None):  # pick_files is a coroutine in Flet 1.0
        files = await self.picker.pick_files("Choose the audio files", allow_multiple=True,
                                             file_type=ft.FilePickerFileType.AUDIO)
        self._take(files)

    def files_chosen(self, result):
        self._take(getattr(result, "files", None))

    def _take(self, files):
        for f in files or []:
            path = getattr(f, "path", None)
            if path and not any(t["kind"] == "file" and t["path"] == path for t in self.tracks):
                self.tracks.append(dict(kind="file", path=path))
        self.rebuild()

    def rebuild(self):
        self.list.controls = [self._row(i) for i in range(len(self.tracks))]
        self._enable()
        self.refresh()

    def _row(self, index):
        """A track as a draggable card: drop it onto another one to reorder."""
        track = self.tracks[index]
        if track["kind"] == "card":
            seconds = track["duration_ms"] // 1000
            text = f"{track['title']} — {track['artist']}  ({seconds // 60}:{seconds % 60:02d})"
        else:
            text = f"{track['path'].rsplit('/', 1)[-1]}  (new)"
        body = self._card_bodies[index] = ft.Container(
            ft.Row([ft.Text(f"{index + 1}. {text}", expand=True),
                    ft.IconButton(ft.Icons.DELETE_OUTLINE, tooltip="Remove",
                                  on_click=lambda e, i=index: self._remove(i))]),
            padding=ft.Padding.symmetric(horizontal=12, vertical=4), border_radius=8)
        drag = ft.Draggable(group="tracks", content=ft.Card(body), data=index)
        return ft.DragTarget(group="tracks", content=drag,
                             on_will_accept=lambda e, i=index: self._will_accept(i, e),
                             on_leave=lambda e, i=index: self._leave(i),
                             on_accept=lambda e, i=index: self._drop(i, e))

    def _will_accept(self, index, e):
        if e.src_id is not None and e.src.data != index:
            body = self._card_bodies[index]
            body.border = ft.Border.all(2, ft.Colors.PRIMARY_CONTAINER)
            body.update()

    def _leave(self, index):
        body = self._card_bodies[index]
        body.border = None
        body.update()

    def _drop(self, index, e):
        self._leave(index)
        if e.src_id is None or e.src.data == index:
            return
        self.tracks.insert(index, self.tracks.pop(e.src.data))
        self.rebuild()

    def _remove(self, index):
        del self.tracks[index]
        self.rebuild()

    # ---- the card session

    async def _request(self, payload):
        """Sends one session request; returns (states, error, ok) once its done arrives."""
        if self.session is None:
            self.session = Run(["sd", "session"])
            self.app.page.run_task(self._session_loop)
        self._done.clear()  # one done per request: the previous one must not release this one
        self._states, self._error = [], None
        await self.session.send(json.dumps(payload))
        await self._done.wait()
        return self._states, self._error, self.ok

    async def _session_loop(self):
        """Pumps the session's events: states are collected for the pending request,
        progress moves the burn bar, done releases the request."""
        session = self.session
        try:
            async for event in session.events():
                if event["event"] == "done":
                    self.ok = event["ok"]
                    self._done.set()
                elif event["event"] == "state":
                    self._states.append(event)
                elif event["event"] == "progress":
                    self.bar.value = event["progress"] / 100
                    self.step.value = event.get("step", "")
                    eta = event.get("eta")
                    if eta:
                        self.step.value += f"  — about {eta} s left"
                    self.refresh()
                elif event["event"] == "error":
                    self._error = event
        finally:
            if self.session is session:
                self.session = None  # dead: the next request starts a new one
            if not self._done.is_set():  # the session died under a pending request
                self.ok = False
                self._done.set()

    async def on_show(self):
        """The rail switched to this page: look for the card at once."""
        if not self.busy:
            await self.find_cards()

    async def _watch_cards(self):
        """Look for a plugged card again every few seconds while this page is shown."""
        while True:
            await asyncio.sleep(5)
            if self.app.gone():
                return  # the window closed under us
            if self.app.body.content is self and not self.busy:
                await self.find_cards()

    async def find_cards(self):
        if self.busy:
            return
        self.busy = True
        states, _, _ = await self._request({"cmd": "devices"})
        disks = [s for s in states if s["name"] == "disk"]
        self.disks = disks
        self.disk.options = [ft.DropdownOption(key=d["path"],
                                               text=f"{d['path']}  {d['model']}  {d['size'] / 1e9:.1f} GB")
                             for d in disks]
        previous = self.disk.value
        paths = [d["path"] for d in disks]
        self.disk.value = previous if previous in paths else (paths[0] if paths else None)
        if not disks:
            self.status.value = "No card found. Put it in the reader: it is looked for every few seconds."
        self.busy = False
        self.refresh()
        if self.disk.value and self.disk.value != previous:
            await self.open_card()  # a card showed up, or another one was picked: read it

    async def open_card(self):
        """Reads the tracks already on the card: the list starts from them. The first
        read asks for the administrator password — once for the whole session."""
        if not self.disk.value or self.busy:
            return
        self.busy = True
        self.status.value = "Reading the card..."
        self.refresh()
        states, error, ok = await self._request({"cmd": "inspect", "source": self.disk.value})
        self.busy = False
        if not ok:
            self.status.value = "The card could not be read."
            self.refresh()
            self.app.show_error("Reading the card failed", error, None)
            return
        self.on_card = next((s for s in states if s["name"] == "card"), {})
        self.tracks = [dict(kind="card", lba=s["lba"], title=s["title"], artist=s["artist"],
                            duration_ms=s["duration_ms"])
                       for s in states if s["name"] == "track"]
        self.status.value = (f"{len(self.tracks)} tracks on the card." if self.on_card.get("directory")
                             else "The card is empty (or not a bonus card): the first burn prepares it.")
        self.rebuild()

    def disk_name(self):
        """The chosen disk as the burn confirmation names it: path, model and size."""
        disk = next((d for d in self.disks if d["path"] == self.disk.value), None)
        if disk is None:
            return self.disk.value or ""
        return f"{disk['path']}  {disk['model'] or 'card'}  {disk['size'] / 1e9:.1f} GB"

    def _enable(self):
        self.burn.disabled = self.busy or not (self.tracks and self.disk.value)

    # ---- burning

    def confirm(self, e=None):
        if not self.disk.value or not self.tracks or self.busy:
            return
        kept = sum(1 for t in self.tracks if t["kind"] == "card")
        added = len(self.tracks) - kept
        if self.on_card.get("directory"):
            removed = self.on_card.get("count", kept) - kept
            text = (f"{added} new tracks are written after the existing data, "
                    f"{removed} track(s) leave the list. The card must stay in the reader.")
        else:
            text = f"The card is prepared with these {added} tracks: everything on it is replaced."
        self.app.page.show_dialog(ft.AlertDialog(
            title="Put the music on the card?",
            content=ft.Column([ft.Text(self.disk_name(), weight=ft.FontWeight.BOLD), ft.Text(text)], tight=True),
            actions=[
                ft.FilledButton("Put on the card",
                                on_click=lambda e: (self.app.page.pop_dialog(),
                                                    self.app.page.run_task(self.burn_now))),
                ft.TextButton("Cancel", on_click=lambda e: self.app.page.pop_dialog()),
            ]))

    async def burn_now(self):
        if self.busy:
            return
        self.busy = True
        plan = [{"kind": "card", "lba": t["lba"]} if t["kind"] == "card" else {"kind": "file", "path": t["path"]}
                for t in self.tracks]
        self.bar.visible = True
        self.bar.value = None  # indeterminate until the first track is converting
        self.step.value = "Preparing the card..."
        self._enable()
        self.refresh()
        _, error, ok = await self._request({"cmd": "burn", "device": self.disk.value, "plan": plan})
        self.busy = False
        self.bar.visible = False
        self._enable()
        self.refresh()
        if self.app.gone():
            return
        if ok:
            self.step.value = "The card is ready: put it in the robot."
            self.app.notify("The card is ready")
            await self.open_card()  # show what the card now holds
        else:
            self.step.value = "The card was not written."
            self.app.show_error("Putting the music on the card failed", error, None)
