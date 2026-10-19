"""Logs page: the live console of both boards, filters, save to file.

The lines come from `bernard --json main monitor` through the runner: the
main board's own lines, and the bonus lines it forwards as BONUS:."""
import time
from pathlib import Path

import flet as ft

from bernard.ui.runner import Run

MAX_LOGS = 2000
SOURCES = {"main": "Main board", "bonus": "Bonus board"}
LEVELS = {"info": "Info", "debug": "Debug", "error": "Errors"}


class LogsPage(ft.Column):
    def __init__(self, app):
        super().__init__(spacing=16, expand=True)
        self.app = app
        self.run = None
        self.quit_sent = False
        self.entries = []  # (time, source, level, text): everything heard
        self.source_checks = {source: ft.Checkbox(label=SOURCES[source], value=True, on_change=self.refilter)
                              for source in SOURCES}
        self.level_checks = {level: ft.Checkbox(label=LEVELS[level], value=True, on_change=self.refilter)
                             for level in LEVELS}
        self.listen = ft.FilledButton(
            "Listen", icon=ft.Icons.PLAY_CIRCLE,
            tooltip="What the boards say, live",
            on_click=lambda e: self.app.page.run_task(self.start))
        self.stop = ft.OutlinedButton(
            "Stop", icon=ft.Icons.STOP_CIRCLE, visible=False,
            on_click=lambda e: self.app.page.run_task(self.stop_listening))
        self.save = ft.OutlinedButton("Save", icon=ft.Icons.SAVE,
                                      tooltip="Write what is shown to a file",
                                      on_click=self.save_logs)
        self.clear = ft.TextButton("Clear", on_click=self.clear_logs)
        self.view = ft.ListView(expand=True, spacing=0, auto_scroll=True)
        self.status = ft.Text("")
        self.controls = [
            ft.Text("Logs", theme_style=ft.TextThemeStyle.HEADLINE_SMALL),
            ft.Text("What the boards say: the main board, and the bonus board through it."),
            ft.Row([self.listen, self.stop, self.save, self.clear], spacing=8),
            ft.Row([*self.source_checks.values(), *self.level_checks.values()], spacing=8, wrap=True),
            self.view,
            self.status,
        ]

    def refresh(self):
        """Update only when this page is the one shown: patches for detached controls
        are dropped by the client ("unknown control"), and there is nothing to see anyway."""
        if self.app.body.content is self:
            self.update()

    def set_listening(self, busy):
        self.listen.disabled = busy
        self.stop.visible = busy
        self.status.value = f"Listening on {self.app.port}..." if busy else ""
        self.refresh()

    async def start(self):
        if not self.app.acquire("listening for logs"):
            return
        self.run = Run(["main", "--port", self.app.port, "monitor"])
        self.quit_sent = False
        self.set_listening(True)
        error = None
        try:
            async for event in self.run.events():
                if event["event"] == "log":
                    self._append(event)
                elif event["event"] == "error":
                    error = event
        finally:
            if not self.app.gone():  # the window may have closed under us
                self.set_listening(False)
                self.app.release()
        if self.app.gone():
            return
        if self.run.ok:
            self.status.value = "Listening stopped."
            self.refresh()
        else:
            self.status.value = "Listening stopped with an error."
            self.refresh()
            self.app.show_error("Listening failed", error, self.run.stderr)

    async def stop_listening(self):
        if not self.run:
            return
        if not self.quit_sent:  # ask the command to stop; click again to force it
            self.quit_sent = True
            await self.run.send("quit")
        else:
            self.run.cancel()

    def _append(self, event):
        entry = (time.strftime("%H:%M:%S"), event.get("source", "main"),
                 event.get("level", "info"), event.get("text", ""))
        self.entries.append(entry)
        if len(self.entries) > MAX_LOGS:
            del self.entries[: len(self.entries) - MAX_LOGS]
        if self._shows(entry):
            self.view.controls.append(self._row(entry))
            self.refresh()

    def _shows(self, entry):
        _, source, level, _ = entry
        source_check = self.source_checks.get(source)
        level_check = self.level_checks.get(level)
        return ((source_check is None or source_check.value)
                and (level_check is None or level_check.value))

    def _filtered(self):
        return [entry for entry in self.entries if self._shows(entry)]

    def refilter(self, e=None):
        self.view.controls = [self._row(entry) for entry in self._filtered()]
        self.refresh()

    @staticmethod
    def _row(entry):
        at, source, level, text = entry
        color = {"error": ft.Colors.ERROR, "debug": ft.Colors.ON_SURFACE_VARIANT}.get(level)
        return ft.Text(f"{at}  {source}  {text}", font_family="monospace", size=12,
                       color=color, selectable=True)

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
        self.view.controls.clear()
        self.refresh()
