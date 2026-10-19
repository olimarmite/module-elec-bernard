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
        self.cancel = ft.TextButton("Cancel", visible=False, on_click=lambda e: self.run and self.run.cancel())
        self.controls = [
            ft.Text("Update", theme_style=ft.TextThemeStyle.HEADLINE_SMALL),
            ft.Text("Builds the latest firmware and puts it on the robot. Keep it plugged in until the end."),
            ft.Row([self.update_all, self.update_main, self.cancel], spacing=8),
            self.bar,
            self.step,
        ]

    def set_busy(self, busy):
        self.update_all.disabled = self.update_main.disabled = busy
        self.cancel.visible = self.bar.visible = busy

    async def start(self, args, title):
        if not self.app.acquire(title):
            return
        self.run = Run(["--port", self.app.port, *args])
        self.set_busy(True)
        self.bar.value = None  # indeterminate until the first progress
        self.step.value = title
        self.update()
        error = None
        try:
            async for event in self.run.events():
                if event["event"] == "progress":
                    self.bar.value = event["progress"] / 100
                    self.step.value = event.get("step", "")
                elif event["event"] == "error":
                    error = event
                self.update()
        finally:
            self.set_busy(False)
            self.app.release()
        if self.run.ok:
            self.step.value = "The robot is up to date."
            self.update()
            self.app.notify("Update finished")
        else:
            self.step.value = "The update did not finish."
            self.update()
            self.app.show_error("The update failed", error, self.run.stderr)
