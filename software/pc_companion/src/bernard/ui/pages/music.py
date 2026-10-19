"""Music card page: the songs on the bonus board's SD card, and what to put on it.

The TUI's flow: the card is found, its songs are read, you add / remove /
reorder / rename, then write. Everything on the card goes through ONE
`bernard --json sd session` process: sudo asks for the password once per
session, when the card is first read — never while merely looking for one.

The names are what Bernard's screen shows: each new song is looked up at once
(`bernard --json sd tags --auto`: its tags when complete, else Shazam /
AcoustID, then MusicBrainz), one at a time in the background, and every name
can be changed by hand. Each row says where its names come from."""
import asyncio
import json

import flet as ft

from bernard.ui import theme
from bernard.ui.eyes import dot_art
from bernard.ui.runner import Run

DISABLED = ft.Colors.with_opacity(0.3, ft.Colors.ON_SURFACE_VARIANT)
LIMITS = {"title": 39, "artist": 35, "album": 31}  # the card's fields (sdcard.FIELDS, without the NUL)


def source_label(source):
    """Where a song's names come from, in the user's words; True when they deserve a look."""
    source = source or ""
    if source == "edited":
        return "Typed by you", False
    if source == "card":
        return "On the card", False
    if source.startswith("tags"):
        return "From the file's tags", False
    if source == "file name":
        return "From the file name: check it", True
    if source.startswith("Shazam?"):
        return "Shazam, not sure: check it", True
    if source.startswith("Shazam"):
        return "Recognized by Shazam", False
    if source.startswith("AcoustID"):
        return "Recognized by AcoustID", False
    if source.startswith("MusicBrainz"):
        return "Found on MusicBrainz", False
    return source or "No name yet", not source

SD_CARD = [  # the empty state, in the eyes' LEDs
    "...######.",
    "..#......#",
    ".#.#.#.#.#",
    "#..#.#.#.#",
    "#........#",
    "#........#",
    "#........#",
    "#........#",
    "##########",
]


class MusicPage(ft.Column):
    def __init__(self, app):
        super().__init__(spacing=theme.S6, expand=True)
        self.app = app
        self.session = None  # the card session: one process, one sudo prompt
        self.busy = False    # a request is in flight
        self.ok = None
        self.tracks = []  # the plan, in order: card songs and new files, each with its names
        self._lookups = []  # (song, again): the names to look up, one at a time
        self._looking = False
        self.disks = []
        self.on_card = {}  # the last inspect: directory, count, used
        self._done = asyncio.Event()
        self._states, self._error = [], None
        self.picker = ft.FilePicker(on_result=self.files_chosen)
        app.page.services.append(self.picker)  # a service control in Flet 1.0
        self.app.page.run_task(self._watch_cards)

        self.burn = theme.primary_button("Write to the card", ft.Icons.SAVE_ALT_ROUNDED, self.confirm)
        self.burn_reason = theme.muted("", size=13)  # why Write is greyed out: a disabled button shows no tooltip
        self.look_up_all = theme.quiet_button("Look up the names", ft.Icons.TRAVEL_EXPLORE_ROUNDED,
                                              lambda e: self.look_up_everything())
        self.add_files = theme.secondary_button("Add songs", ft.Icons.ADD_ROUNDED,
                                                lambda e: self.app.page.run_task(self.pick))

        # the card in the reader
        self.disk = ft.Dropdown(options=[], dense=True, width=260, border_radius=theme.R_ROW,
                                text_style=ft.TextStyle(font_family=theme.MONO, size=13),
                                border_color=ft.Colors.OUTLINE_VARIANT, visible=False,
                                tooltip="Several cards: pick the robot's",
                                on_select=lambda e: self.app.page.run_task(self.open_card))
        self.find = theme.quiet_button("Look again", ft.Icons.REFRESH_ROUNDED,
                                       lambda e: self.app.page.run_task(self.find_cards))
        self.card_name = theme.heading("Looking for the card...")
        self.card_info = theme.muted("", size=14)
        self.meter = ft.ProgressBar(value=0, bar_height=6, border_radius=3, year_2023=True, width=220,
                                    visible=False)
        self.meter_text = theme.mono("", size=12, visible=False)
        self.card_bar = theme.card(ft.Row([
            ft.Container(ft.Icon(ft.Icons.SD_CARD_ROUNDED, color=ft.Colors.ON_PRIMARY_CONTAINER, size=22),
                         bgcolor=ft.Colors.PRIMARY_CONTAINER, border_radius=24, width=44, height=44,
                         alignment=ft.Alignment.CENTER),
            ft.Column([self.card_name, self.card_info], spacing=2, expand=True),
            ft.Column([self.meter, self.meter_text], spacing=theme.S1,
                      horizontal_alignment=ft.CrossAxisAlignment.END),
            self.disk, self.find,
        ], spacing=theme.S4, vertical_alignment=ft.CrossAxisAlignment.CENTER), padding=theme.S4)

        # the songs
        self.count = theme.muted("", size=14)
        self.list = ft.ReorderableListView(controls=[], spacing=theme.S2, expand=True,
                                           show_default_drag_handles=False, on_reorder=self._reorder,
                                           padding=ft.Padding.only(bottom=theme.S2))
        self.empty_title = theme.heading("")
        self.empty_text = theme.muted("", size=15, text_align=ft.TextAlign.CENTER)
        self.empty = theme.well(ft.Column([
            dot_art(SD_CARD, dot=9, gap=4), ft.Container(height=theme.S2), self.empty_title, self.empty_text],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=theme.S2, tight=True),
            padding=theme.S12, alignment=ft.Alignment.CENTER, expand=True)

        # writing
        self.bar = ft.ProgressBar(value=None, bar_height=8, border_radius=4, year_2023=True)
        self.step = theme.body("")
        self.eta = theme.mono("")
        self.writing = theme.card(ft.Column([
            ft.Row([theme.heading("Writing the card"), self.eta], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            self.bar, self.step,
            theme.muted("Keep the card in the reader until the end.", size=13),
        ], spacing=theme.S3), visible=False)
        self.status = theme.muted("", size=14)  # the last result, under the list

        self.controls = [
            ft.Row([theme.page_header("Music card", "The songs on the bonus board's SD card. "
                                                    "Put the card in this computer's reader."),
                    ft.Column([self.burn, self.burn_reason], spacing=theme.S1,
                              horizontal_alignment=ft.CrossAxisAlignment.END)],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN, vertical_alignment=ft.CrossAxisAlignment.START),
            self.card_bar,
            ft.Row([ft.Row([theme.heading("Songs"), self.count], spacing=theme.S3,
                           vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    ft.Row([self.look_up_all, self.add_files], spacing=theme.S2)],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            self.empty,
            self.list,
            self.writing,
            self.status,
        ]
        self.rebuild()

    def refresh(self):
        """Update only when this page is the one shown: patches for detached controls
        are dropped by the client ("unknown control"), and there is nothing to see anyway."""
        body = getattr(self.app, "body", None)  # not yet while the app builds its pages
        if body is not None and body.content is self:
            self.update()

    # ---- the songs

    async def pick(self, e=None):  # pick_files is a coroutine in Flet 1.0
        files = await self.picker.pick_files("Choose the songs", allow_multiple=True,
                                             file_type=ft.FilePickerFileType.AUDIO)
        self._take(files)

    def files_chosen(self, result):
        self._take(getattr(result, "files", None))

    def _take(self, files):
        for f in files or []:
            path = getattr(f, "path", None)
            if path and not any(t["kind"] == "file" and t["path"] == path for t in self.tracks):
                song = dict(kind="file", path=path, title="", artist="", album="", source="", message="")
                self.tracks.append(song)
                self._look_up(song)  # the names the screen will show, at once
        self.rebuild()

    # ---- the names

    def _look_up(self, song, again=False):
        """Queue a song's names: `again` asks the services even when its tags are complete."""
        song["looking"] = True
        self._lookups.append((song, again))
        if not self._looking:
            self._looking = True
            self.app.page.run_task(self._lookup_loop)

    def look_up_everything(self):
        """The header's "Look up the names": every song not looked up yet (the card's songs by
        their names and length, the new ones by their sound)."""
        for song in self.tracks:
            if not song.get("looking") and song.get("source") in ("card", "file name", "", None):
                self._look_up(song, again=True)
        self.rebuild()

    async def _lookup_loop(self):
        try:
            while self._lookups:
                song, again = self._lookups.pop(0)
                if not any(song is t for t in self.tracks):
                    continue  # taken out of the list meanwhile
                if song["kind"] == "file":
                    args = ["sd", "tags", "--auto", *(["--again"] if again else []), song["path"]]
                else:
                    args = ["sd", "tags", "--auto", "--title", song["title"], "--artist", song["artist"],
                            "--album", song.get("album", ""), "--duration", str(song["duration_ms"] / 1000)]
                found = None
                async for event in Run(args).events():
                    if event.get("event") == "state" and event.get("name") == "tags":
                        found = event
                song["looking"] = False
                if found and (found["source"] != song.get("source") or found["title"] != song.get("title")
                              or song["kind"] == "file"):
                    for name in ("title", "artist", "album", "source"):
                        song[name] = found.get(name, "")
                song["message"] = (found or {}).get("message", "the lookup did not finish")
                if self.app.gone():
                    return
                self.rebuild()
        finally:
            self._looking = False

    def edit_names(self, index):
        """The pencil: change a song's names by hand, or look them up again."""
        song = self.tracks[index]
        fields = {name: ft.TextField(label=name.capitalize(), value=song.get(name, ""), max_length=limit,
                                     dense=True, border_radius=theme.R_ROW, width=460,
                                     text_style=ft.TextStyle(font_family=theme.BODY, size=15))
                  for name, limit in LIMITS.items()}
        label, _ = source_label(song.get("source"))

        def save(e):
            self.app.page.pop_dialog()
            self.set_names(index, {name: field.value or "" for name, field in fields.items()})

        def again(e):
            self.app.page.pop_dialog()
            self._look_up(song, again=True)
            self.rebuild()

        self.app.page.show_dialog(ft.AlertDialog(
            title=ft.Text("The names on Bernard's screen", font_family=theme.DISPLAY, size=24),
            content=ft.Column([
                theme.muted(f"{label}." + (f" {song['message'][:1].upper()}{song['message'][1:]}."
                                           if song.get("message") else ""), size=13),
                *fields.values(),
                theme.muted("The screen shows plain letters: accents are dropped (é becomes e).", size=13),
            ], tight=True, spacing=theme.S3, width=460),
            actions=[theme.quiet_button("Look it up again", ft.Icons.TRAVEL_EXPLORE_ROUNDED, again),
                     theme.quiet_button("Cancel", on_click=lambda e: self.app.page.pop_dialog()),
                     theme.primary_button("Save", on_click=save)],
            bgcolor=ft.Colors.SURFACE_CONTAINER, shape=ft.RoundedRectangleBorder(radius=theme.R_CARD)))

    def set_names(self, index, names):
        song = self.tracks[index]
        title = (names.get("title") or "").strip()
        if not title:
            self.app.notify("A song needs a title")
            return
        for name in LIMITS:
            song[name] = (names.get(name) or "").strip()[:LIMITS[name]]
        song["source"], song["message"] = "edited", ""
        self.rebuild()

    def rebuild(self):
        self.list.controls = [self._row(i) for i in range(len(self.tracks))]
        self.list.visible = bool(self.tracks)
        self.empty.visible = not self.tracks
        self._empty_text()
        seconds = sum(t.get("duration_ms", 0) for t in self.tracks if t["kind"] == "card") // 1000
        added = sum(1 for t in self.tracks if t["kind"] == "file")
        self.count.value = (f"{len(self.tracks)} songs" + (f" · {theme.clock(seconds)} on the card" if seconds else "")
                            + (f" · {added} new" if added else "")) if self.tracks else ""
        self.look_up_all.visible = bool(self.tracks)
        self._enable()
        self.refresh()

    def _row(self, index):
        """One song: the handle drags it, the bin takes it out of the list."""
        track = self.tracks[index]
        if track["kind"] == "card":
            right = theme.mono(theme.clock(track["duration_ms"] // 1000))
        else:
            right = theme.tag("New", color=ft.Colors.ON_PRIMARY_CONTAINER, bgcolor=ft.Colors.PRIMARY_CONTAINER)
        name = track.get("title") or track.get("path", "").rsplit("/", 1)[-1] or "Untitled"
        if track.get("looking"):
            by = ft.Row([ft.ProgressRing(width=12, height=12, stroke_width=2),
                         theme.muted("Looking up the name...", size=13)], spacing=theme.S2)
        else:
            label, check = source_label(track.get("source"))
            if not track.get("artist") and not check:  # the screen would show a title alone
                label, check = f"{label}, no artist: check it", True
            who = " · ".join(part for part in (track.get("artist"), track.get("album")) if part)
            by = ft.Row([theme.muted(who or "No artist", size=13, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                         ft.Row([ft.Icon(ft.Icons.ERROR_OUTLINE_ROUNDED, size=14, color=ft.Colors.SECONDARY)]
                                if check else [], tight=True),
                         ft.Text(label, font_family=theme.MEDIUM if check else theme.BODY, size=12,
                                 color=ft.Colors.SECONDARY if check else ft.Colors.ON_SURFACE_VARIANT)],
                        spacing=theme.S2)
        return ft.Container(
            ft.Row([
                ft.ReorderableDragHandle(ft.Icon(ft.Icons.DRAG_INDICATOR_ROUNDED, color=ft.Colors.ON_SURFACE_VARIANT),
                                         mouse_cursor=ft.MouseCursor.GRAB),
                theme.mono(f"{index + 1:>2}", size=13, width=24),
                ft.Column([ft.Text(name, font_family=theme.SEMIBOLD, size=15, color=ft.Colors.ON_SURFACE,
                                   max_lines=1, overflow=ft.TextOverflow.ELLIPSIS), by],
                          spacing=2, expand=True),
                right,
                ft.IconButton(ft.Icons.EDIT_OUTLINED, tooltip="Change the names", icon_size=18,
                              icon_color=ft.Colors.ON_SURFACE_VARIANT, disabled_color=DISABLED,
                              disabled=self.busy or bool(track.get("looking")),
                              on_click=lambda e, i=index: self.edit_names(i)),
                # the keyboard's way to reorder (the handle needs a mouse)
                ft.IconButton(ft.Icons.ARROW_UPWARD_ROUNDED, tooltip="Move up", icon_size=18,
                              icon_color=ft.Colors.ON_SURFACE_VARIANT, disabled_color=DISABLED, disabled=self.busy or index == 0,
                              on_click=lambda e, i=index: self._move(i, i - 1)),
                ft.IconButton(ft.Icons.ARROW_DOWNWARD_ROUNDED, tooltip="Move down", icon_size=18,
                              icon_color=ft.Colors.ON_SURFACE_VARIANT, disabled_color=DISABLED,
                              disabled=self.busy or index == len(self.tracks) - 1,
                              on_click=lambda e, i=index: self._move(i, i + 1)),
                ft.IconButton(ft.Icons.DELETE_OUTLINE_ROUNDED, tooltip="Take it off the card",
                              icon_color=ft.Colors.ON_SURFACE_VARIANT, disabled_color=DISABLED,
                              disabled=self.busy, on_click=lambda e, i=index: self._remove(i)),
            ], spacing=theme.S3, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            key=f"{track['kind']}:{track.get('lba', track.get('path'))}",
            bgcolor=ft.Colors.SURFACE_CONTAINER, border_radius=theme.R_ROW,
            padding=ft.Padding.only(left=8, right=8, top=8, bottom=8))

    def _reorder(self, e):
        self._move(e.old_index, e.new_index)

    def _move(self, old, new):
        if old is None or new is None or old == new:
            return
        self.tracks.insert(new, self.tracks.pop(old))
        self.rebuild()

    def _remove(self, index):
        del self.tracks[index]
        self.rebuild()

    def _empty_text(self):
        if not self.disk.value:
            self.empty_title.value = "No card in the reader"
            self.empty_text.value = ("Take the SD card out of Bernard's bonus board and put it in this "
                                     "computer's reader. It is looked for every few seconds.")
        elif self.on_card.get("directory"):
            self.empty_title.value = "No songs left"
            self.empty_text.value = "Add songs, or look at the card again to get its songs back."
        else:
            self.empty_title.value = "This card has no songs yet"
            self.empty_text.value = ("Add songs. The first write prepares the card: everything on it "
                                     "is replaced.")

    def _names(self, song):
        return {name: song.get(name, "") for name in ("title", "artist", "album", "source")}

    def _plan(self):
        """The burn plan: kept and new songs in order, with their names when they changed or were found."""
        plan = []
        for t in self.tracks:
            if t["kind"] == "card":
                entry = {"kind": "card", "lba": t["lba"]}
                if (t["title"], t["artist"], t.get("album", "")) != self.on_card.get("names", {}).get(t["lba"]):
                    entry["meta"] = self._names(t)  # renamed: only the directory changes on the card
            else:
                entry = {"kind": "file", "path": t["path"]}
                if t.get("title"):
                    entry["meta"] = self._names(t)
            plan.append(entry)
        return plan

    def changed(self):
        """The list differs from what the card holds: something to write."""
        return self._plan() != [{"kind": "card", "lba": lba} for lba in self.on_card.get("lbas", [])]

    def _enable(self):
        looking = sum(1 for t in self.tracks if t.get("looking"))
        reason = ("Writing the card." if self.busy and self.writing.visible
                  else "Put the card in the reader first." if not self.disk.value
                  else "Add songs first." if not self.tracks
                  else f"Looking up {looking} song name{'s' * (looking != 1)}..." if looking
                  else "Nothing changed yet: add, remove, move or rename songs." if not self.changed() else None)
        self.burn.disabled = bool(reason) or self.busy
        self.burn.tooltip = "Convert the new songs and write the list to the card"
        self.burn_reason.value = reason or ""  # said under the button
        self.add_files.disabled = self.busy and self.writing.visible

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
        progress moves the writing bar, done releases the request."""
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
                    self.step.value = event.get("step", "")[:1].upper() + event.get("step", "")[1:]
                    eta = event.get("eta")
                    self.eta.value = f"about {theme.clock(eta)} left" if eta else ""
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
        """The sidebar switched to this page: look for the card at once."""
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

    def disk_name(self):
        """The chosen disk as the write confirmation names it: path, model and size."""
        disk = self._disk()
        if disk is None:
            return self.disk.value or ""
        return f"{disk['path']}  {disk['model'] or 'card'}  {disk['size'] / 1e9:.1f} GB"

    def _disk(self):
        return next((d for d in self.disks if d["path"] == self.disk.value), None)

    def _paint_card(self):
        disk = self._disk()
        if disk is None:
            self.card_name.value = "No card in the reader"
            self.card_info.value = "Looked for every few seconds"
            self.meter.visible = self.meter_text.visible = False
            return
        self.card_name.value = f"{disk['model'] or 'SD card'} · {disk['size'] / 1e9:.1f} GB"
        used = self.on_card.get("used")
        if self.on_card.get("directory"):
            self.card_info.value = f"{disk['path']} · {self.on_card.get('count', 0)} songs on it"
        else:
            self.card_info.value = f"{disk['path']} · not prepared for Bernard yet" if self.on_card else disk["path"]
        self.meter.visible = self.meter_text.visible = bool(used)
        if used:
            self.meter.value = min(1, used / disk["size"])
            self.meter_text.value = f"{used / 1e9:.2f} of {disk['size'] / 1e9:.1f} GB used"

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
        self.disk.visible = len(disks) > 1
        previous = self.disk.value
        paths = [d["path"] for d in disks]
        self.disk.value = previous if previous in paths else (paths[0] if paths else None)
        if not disks:
            self.on_card = {}
            if not any(t["kind"] == "file" for t in self.tracks):
                self.tracks = []
        self.busy = False
        self._paint_card()
        self.rebuild()
        if self.disk.value and self.disk.value != previous:
            await self.open_card()  # a card showed up, or another one was picked: read it

    async def open_card(self):
        """Reads the songs already on the card: the list starts from them. The first
        read asks for the administrator password — once for the whole session."""
        if not self.disk.value or self.busy:
            return
        self.busy = True
        self.card_info.value = "Reading the card (your password may be asked once)..."
        self.app.activity("Reading the card...", "busy")
        self.refresh()
        states, error, ok = await self._request({"cmd": "inspect", "source": self.disk.value})
        self.busy = False
        if not self.app.busy:
            self.app.rest()
        if not ok:
            self.on_card = {}
            self._paint_card()
            self.card_info.value = "The card could not be read"
            self.rebuild()
            self.app.show_error("Bernard could not read the card", error, None)
            return
        self.on_card = dict(next((s for s in states if s["name"] == "card"), {}))
        self.tracks = [dict(kind="card", lba=s["lba"], title=s["title"], artist=s["artist"],
                            album=s.get("album", ""), source="card", message="", duration_ms=s["duration_ms"])
                       for s in states if s["name"] == "track"]
        self.on_card["lbas"] = [t["lba"] for t in self.tracks]  # as on the card: what changed() compares
        self.on_card["names"] = {t["lba"]: (t["title"], t["artist"], t["album"]) for t in self.tracks}
        self._paint_card()
        self.status.value = ""
        self.rebuild()

    # ---- writing

    def confirm(self, e=None):
        if not self.disk.value or not self.tracks or self.busy:
            return
        kept = sum(1 for t in self.tracks if t["kind"] == "card")
        added = len(self.tracks) - kept
        if self.on_card.get("directory"):
            removed = self.on_card.get("count", kept) - kept
            kept_order = [t["lba"] for t in self.tracks if t["kind"] == "card"]
            moved = kept_order != [lba for lba in self.on_card.get("lbas", []) if lba in kept_order]
            changes = [text for text, hit in (
                (f"{added} new song{'s' * (added != 1)} added after the ones already there", added),
                (f"{removed} song{'s' * (removed != 1)} taken off the list", removed),
                ("the new order saved", moved)) if hit]
            sentence = ", ".join(changes[:-1]) + (" and " if len(changes) > 1 else "") + changes[-1]
            lines = [theme.body(sentence[:1].upper() + sentence[1:] + ".")]
        else:
            lines = [theme.body(f"The card is prepared with these {added} songs."),
                     ft.Text("Everything on it now is erased.", font_family=theme.SEMIBOLD, size=15,
                             color=ft.Colors.ERROR)]
        self.app.page.show_dialog(ft.AlertDialog(
            title=ft.Text("Write to this card?", font_family=theme.DISPLAY, size=24),
            content=ft.Column([
                theme.well(ft.Row([ft.Icon(ft.Icons.SD_CARD_ROUNDED, color=ft.Colors.ON_SURFACE_VARIANT),
                                   ft.Text(self.disk_name(), font_family=theme.MONO_MEDIUM, size=14,
                                           color=ft.Colors.ON_SURFACE)], spacing=theme.S3), padding=theme.S3),
                *lines,
                theme.muted("Keep the card in the reader until the end.", size=14),
            ], tight=True, spacing=theme.S3, width=460),
            actions=[theme.quiet_button("Cancel", on_click=lambda e: self.app.page.pop_dialog()),
                     theme.primary_button("Write to the card", ft.Icons.SAVE_ALT_ROUNDED,
                                          on_click=lambda e: (self.app.page.pop_dialog(),
                                                              self.app.page.run_task(self.burn_now)))],
            bgcolor=ft.Colors.SURFACE_CONTAINER, shape=ft.RoundedRectangleBorder(radius=theme.R_CARD)))

    async def burn_now(self):
        if self.busy:
            return
        self.busy = True
        plan = self._plan()
        self.writing.visible = True
        self.bar.value = None  # moving until the first song is converting
        self.step.value = "Preparing the card..."
        self.eta.value = ""
        self.status.value = ""
        self.app.activity("Writing the music card...", "busy")
        self.rebuild()
        _, error, ok = await self._request({"cmd": "burn", "device": self.disk.value, "plan": plan})
        self.busy = False
        self.writing.visible = False
        if self.app.gone():
            return
        if ok:
            self.status.value = "The card is ready: put it back in Bernard."
            self.app.rest()
            self.app.react("heart")
            self.app.notify("The card is ready")
            await self.open_card()  # show what the card now holds
        else:
            self.status.value = "The card was not written."
            self.rebuild()
            self.app.show_error("Bernard could not write the card", error, None)
