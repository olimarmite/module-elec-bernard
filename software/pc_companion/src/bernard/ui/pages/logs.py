"""Logs page: what both boards say, live, with filters, search and save.

The lines come from `bernard --json main monitor` through the runner: the
main board's own lines, and the bonus lines it forwards as BONUS:. The console
is the robot's dark face color in both themes: this is where Bernard speaks."""
import asyncio
import time
from pathlib import Path

import flet as ft

from bernard.ui import theme
from bernard.ui.runner import Run

MAX_LOGS = 2000
SOURCES = {"main": "Main board", "bonus": "Bonus board"}
LEVELS = {"info": "Info", "debug": "Debug", "error": "Errors"}

# Fixed colors: the console is always dark (contrast on theme.FACE >= 4.5:1)
INK = "#EDE3D3"
DIM = "#9A8D7F"
SOURCE_COLORS = {"main": "#F0994E", "bonus": "#8DB6A6"}
ERROR_INK = "#F09A8A"


class LogsPage(ft.Column):
    def __init__(self, app):
        super().__init__(spacing=theme.S4, expand=True)
        self.app = app
        self.run = None
        self.quit_sent = False
        self.entries = []  # (time, source, level, text): everything heard
        self.shown = {**{s: True for s in SOURCES}, **{lvl: True for lvl in LEVELS}}
        self.query = ""

        self.listen = theme.primary_button("Listen", ft.Icons.HEARING_ROUNDED, self._listen_clicked)
        self.through = None  # another page's command brings the lines (the Player)
        self.live = ft.Row([ft.Container(width=10, height=10, border_radius=5, bgcolor=ft.Colors.PRIMARY),
                            ft.Text("", font_family=theme.SEMIBOLD, size=14, color=ft.Colors.ON_SURFACE)],
                           spacing=theme.S2, visible=False)
        self.reason = theme.muted("", size=13)  # why Listen is greyed out: a disabled button shows no tooltip
        self.chips = {key: theme.chip(label, on_select=lambda e, k=key: self._toggle(k))
                      for key, label in {**SOURCES, **LEVELS}.items()}
        self.search = ft.TextField(
            hint_text="Search", prefix_icon=ft.Icons.SEARCH_ROUNDED, dense=True, width=220,
            border_radius=theme.R_ROW, border_color=ft.Colors.OUTLINE_VARIANT, filled=True,
            fill_color=ft.Colors.SURFACE_CONTAINER, text_style=ft.TextStyle(font_family=theme.BODY, size=14),
            on_change=self._searched)
        self.follow = ft.Switch(label="Follow", value=True, on_change=self._follow_changed,
                                tooltip="Keep the newest line in view")
        self.save = theme.quiet_button("Save", ft.Icons.SAVE_ALT_ROUNDED, self.save_logs)
        self.clear = theme.quiet_button("Clear", ft.Icons.DELETE_SWEEP_OUTLINED, self.clear_logs)

        self.view = ft.ListView(expand=True, spacing=2, auto_scroll=True, padding=theme.S4)
        self.empty = ft.Container(ft.Column([
            ft.Text("Nothing heard yet", font_family=theme.DISPLAY, size=22, color=INK),
            ft.Text("Press Listen: the main board restarts, then everything both boards say shows up here.",
                    font_family=theme.BODY, size=14, color=DIM, text_align=ft.TextAlign.CENTER, width=420),
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=theme.S2, tight=True),
            alignment=ft.Alignment.CENTER, expand=True)
        self.console = ft.Container(ft.Stack([self.empty, self.view], expand=True),
                                    bgcolor=theme.FACE, border_radius=theme.R_CARD, expand=True,
                                    clip_behavior=ft.ClipBehavior.ANTI_ALIAS)
        self.count = theme.mono("", size=12)
        self.controls = [
            ft.Row([theme.page_header("Logs", "What the boards say: the main board, and the bonus board "
                                              "through it."),
                    ft.Column([ft.Row([self.live, self.listen], spacing=theme.S3), self.reason], spacing=theme.S1,
                              horizontal_alignment=ft.CrossAxisAlignment.END)],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN, vertical_alignment=ft.CrossAxisAlignment.START),
            ft.Row([
                ft.Row([self.chips["main"], self.chips["bonus"],
                        ft.Container(width=1, height=24, bgcolor=ft.Colors.OUTLINE_VARIANT),
                        self.chips["info"], self.chips["debug"], self.chips["error"]], spacing=theme.S2),
                ft.Container(expand=True),
                self.search, self.follow,
            ], spacing=theme.S3, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            self.console,
            ft.Row([self.count, ft.Row([self.save, self.clear], spacing=0)],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        ]
        self._paint()
        self.port_changed()

    def refresh(self):
        """Update only when this page is the one shown: patches for detached controls
        are dropped by the client ("unknown control"), and there is nothing to see anyway."""
        body = getattr(self.app, "body", None)
        if body is not None and body.content is self:
            self.update()

    # ---- listening

    def port_changed(self):
        reason = self.app.port_reason() if not self.run else None
        self.listen.disabled = bool(reason)
        self.listen.visible = self.through is None  # live through the Player: nothing to start
        self.listen.tooltip = "Stop listening" if self.run else "Listen to both boards, live"
        self.reason.value = reason or ""
        self.refresh()

    def live_through(self, who):
        """The lines come through another page's command (`who`), or no more (None)."""
        self.through = who
        self.live.visible = who is not None
        self.live.controls[1].value = f"Live through {who}" if who else ""
        self.port_changed()

    def hear(self, event):
        """A board line from another page's command."""
        if event.get("event") == "log":
            self._append(event)

    def _listen_clicked(self, e=None):
        self.app.page.run_task(self.stop_listening if self.run else self.start)

    async def start(self):
        if self.run or self.through:
            return
        taken, _ = await self.app.take_port("Listening to the boards", stop=self.stop_and_wait, holder=self)
        if not taken:
            return
        self.run = Run(["main", "--port", self.app.port, "monitor"])
        self._ended = asyncio.Event()
        self.quit_sent = False
        theme.set_label(self.listen, "Stop", ft.Icons.STOP_ROUNDED)
        self.port_changed()
        self.app.activity(f"Listening on {self.app.port}...", "idle")
        error = None
        run = self.run
        try:
            async for event in run.events():
                if event["event"] == "log":
                    self._append(event)
                elif event["event"] == "error":
                    error = event
        finally:
            self.run = None
            self._ended.set()
            if not self.app.gone():  # the window may have closed under us
                theme.set_label(self.listen, "Listen", ft.Icons.HEARING_ROUNDED)
                self.app.release()
        if self.app.gone():
            return
        if run.ok:
            if not self.app.busy:
                self.app.rest()
        else:
            self.app.show_error("Bernard stopped talking", error, run.stderr)
        self.refresh()

    async def stop_and_wait(self):
        """Another page takes the port (the Player, an update): stop, and return once stopped."""
        if not self.run:
            return
        ended = self._ended
        await self.stop_listening()
        try:
            await asyncio.wait_for(ended.wait(), 5)
        except asyncio.TimeoutError:
            if self.run:
                self.run.cancel()
            await ended.wait()

    async def stop_listening(self):
        if not self.run:
            return
        if not self.quit_sent:  # ask the command to stop; click again to force it
            self.quit_sent = True
            await self.run.send("quit")
        else:
            self.run.cancel()

    # ---- the lines

    def _append(self, event):
        entry = (time.strftime("%H:%M:%S"), event.get("source", "main"),
                 event.get("level", "info"), event.get("text", ""))
        self.entries.append(entry)
        if len(self.entries) > MAX_LOGS:
            del self.entries[: len(self.entries) - MAX_LOGS]
            self._paint()  # the oldest lines leave the view too
        elif self._shows(entry):
            self.view.controls.append(self._row(entry))
            self._counts()
        self.refresh()

    def _shows(self, entry):
        _, source, level, text = entry
        return (self.shown.get(source, True) and self.shown.get(level, True)
                and (not self.query or self.query in text.lower()))

    def _filtered(self):
        return [entry for entry in self.entries if self._shows(entry)]

    def _paint(self):
        self.view.controls = [self._row(entry) for entry in self._filtered()]
        self._counts()

    def _counts(self):
        shown = len(self.view.controls)
        self.empty.visible = not self.entries
        self.count.value = (f"{shown} of {len(self.entries)} lines" if shown != len(self.entries)
                            else f"{shown} lines") if self.entries else ""

    def _toggle(self, key):
        self.shown[key] = self.chips[key].selected
        self._paint()
        self.refresh()

    def _searched(self, e=None):
        self.query = (self.search.value or "").strip().lower()
        self._paint()
        self.refresh()

    def _follow_changed(self, e=None):
        self.view.auto_scroll = self.follow.value
        self.refresh()

    @staticmethod
    def _row(entry):
        at, source, level, text = entry
        color = ERROR_INK if level == "error" else DIM if level == "debug" else INK
        return ft.Text(spans=[
            ft.TextSpan(f"{at}  ", ft.TextStyle(color=DIM)),
            ft.TextSpan(f"{source:<5}  ", ft.TextStyle(color=SOURCE_COLORS.get(source, DIM),
                                                      font_family=theme.MONO_MEDIUM)),
            *([ft.TextSpan("error  ", ft.TextStyle(color=ERROR_INK, font_family=theme.MONO_MEDIUM))]
              if level == "error" else []),  # said, not only colored
            ft.TextSpan(text, ft.TextStyle(color=color)),
        ], font_family=theme.MONO, size=13, selectable=True)

    def save_logs(self, e=None):
        entries = self._filtered()
        if not entries:
            self.app.notify("Nothing to save yet")
            return
        folder = Path.home() / "bernard-logs"
        folder.mkdir(exist_ok=True)
        path = folder / time.strftime("%Y%m%d-%H%M%S.log")
        path.write_text("".join(f"{at} {source} {level} {text}\n" for at, source, level, text in entries))
        self.app.notify(f"Saved to {path}")

    def clear_logs(self, e=None):
        self.entries.clear()
        self._paint()
        self.refresh()
