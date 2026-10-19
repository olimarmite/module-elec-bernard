"""Update page: flash the boards (bernard flash ...)."""
import flet as ft

from bernard.ui.runner import Run


class UpdatePage(ft.Column):
    def __init__(self, app):
        super().__init__(spacing=16, expand=True)
        self.app = app
        self.run = None
        self.step = ft.Text("")
        self.bar = ft.ProgressBar(value=0, visible=False)
        self.update_all = ft.FilledButton(
            "Update the robot", icon=ft.Icons.SYSTEM_UPDATE,
            tooltip="Both boards: the bonus board, then the main board",
            on_click=lambda e: self.app.page.run_task(self.start, ["flash", "bonus"], "Updating the robot"))
        self.update_main = ft.OutlinedButton(
            "Main board only", tooltip="Only the main board's firmware",
            on_click=lambda e: self.app.page.run_task(self.start, ["flash", "main"], "Updating the main board"))
        self.cancelled = False
        self.cancel = ft.TextButton("Cancel", visible=False, on_click=self.cancel_run)
        self.controls = [
            ft.Text("Update", theme_style=ft.TextThemeStyle.HEADLINE_SMALL),
            ft.Text("Builds the latest firmware and puts it on the robot. Keep it plugged in until the end."),
            ft.Row([self.update_all, self.update_main, self.cancel], spacing=8),
            self.bar,
            self.step,
        ]

    def refresh(self):
        """Update only when this page is the one shown: patches for detached controls
        are dropped by the client ("unknown control"), and there is nothing to see anyway."""
        if self.app.body.content is self:
            self.update()

    def set_busy(self, busy):
        self.update_all.disabled = self.update_main.disabled = busy
        self.cancel.visible = self.bar.visible = busy

    def cancel_run(self, e=None):
        if self.run:
            self.cancelled = True
            self.run.cancel()

    async def start(self, args, title):
        if not self.app.acquire(title):
            return
        self.run = Run(["--port", self.app.port, *args])
        self.cancelled = False
        self.set_busy(True)
        self.bar.value = None  # indeterminate until the first progress
        self.step.value = title
        self.refresh()
        error = None
        try:
            async for event in self.run.events():
                if event["event"] == "progress":
                    self.bar.value = event["progress"] / 100
                    self.step.value = event.get("step", "")
                elif event["event"] == "error":
                    error = event
                self.refresh()
        finally:
            if not self.app.gone():  # the window may have closed under us
                self.set_busy(False)
                self.app.release()
        if self.app.gone():
            return
        if self.run.ok:
            self.step.value = "The robot is up to date."
            self.refresh()
            self.app.notify("Update finished")
        elif self.cancelled:
            # say what was left: flashing the bonus puts the flasher on the main board first
            self.step.value = ("Cancelled. The main board may still run the flasher: "
                               "update it again to restore it." if args[1:2] == ["bonus"]
                               else "Cancelled. Update the main board again before using the robot.")
            self.refresh()
        else:
            self.step.value = "The update did not finish."
            self.refresh()
            self.app.show_error("The update failed", error, self.run.stderr)
