"""Update page: put the latest firmware on the robot (bernard flash ...).

A guided flow: choose what to update, see the steps in the user's words, and
follow them as `bernard --json flash` reports its progress."""
import flet as ft

from bernard.ui import theme
from bernard.ui.runner import Run

# (the user's words, what it means, the start of the command's progress step)
PLANS = {
    "bonus": dict(
        args=["flash", "bonus"], title="Updating the robot",
        steps=[("Build the firmware", "The latest code of both boards, compiled on this computer",
                "building the bonus"),
               ("Turn the main board into a relay", "It passes the update on to the bonus board",
                "flasher firmware"),
               ("Update the bonus board", "Through the main board: the music player and its speaker",
                "flashing the bonus"),
               ("Update the main board", "Its own firmware back: eyes, screen, buttons",
                "main firmware back")]),
    "main": dict(
        args=["flash", "main"], title="Updating the main board",
        steps=[("Build the firmware", "The latest main board code, compiled on this computer",
                "building the main"),
               ("Update the main board", "Eyes, screen, buttons, sensors", "flashing the main")]),
}


class UpdatePage(ft.Column):
    def __init__(self, app):
        super().__init__(spacing=theme.S6, expand=True, scroll=ft.ScrollMode.AUTO)
        self.app = app
        self.run = None
        self.cancelled = False
        self.choice = "bonus"
        self.current = -1  # the step running

        self.start_button = theme.primary_button("Update Bernard", ft.Icons.SYSTEM_UPDATE_ALT_ROUNDED,
                                                 lambda e: self.app.page.run_task(self.start))
        self.cancel = theme.quiet_button("Cancel", ft.Icons.CLOSE_ROUNDED, self.cancel_run, visible=False)
        self.reason = theme.muted("", size=13)  # why the button is greyed out: a disabled button shows no tooltip
        self.options = ft.RadioGroup(
            value=self.choice, on_change=self._chosen,
            content=ft.Column([
                self._option("bonus", "The whole robot", "Both boards, one after the other. About two minutes.",
                             recommended=True),
                self._option("main", "Only the main board", "When only its code changed. About thirty seconds."),
            ], spacing=theme.S2))
        self.bar = ft.ProgressBar(value=0, bar_height=8, border_radius=4, year_2023=True, visible=False)
        self.steps = ft.Column(spacing=theme.S1)
        self.result = theme.muted("", size=15)
        self.controls = [
            ft.Row([theme.page_header("Update", "Put the latest firmware on Bernard. "
                                                "Keep the USB cable plugged in until the end."),
                    ft.Column([ft.Row([self.cancel, self.start_button], spacing=theme.S2), self.reason],
                              spacing=theme.S1, horizontal_alignment=ft.CrossAxisAlignment.END)],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN, vertical_alignment=ft.CrossAxisAlignment.START),
            ft.Row([
                ft.Container(ft.Column([theme.heading("What to update"), self.options], spacing=theme.S3),
                             width=360),
                theme.card(ft.Column([ft.Row([theme.heading("The steps"), self.result],
                                             alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                                      self.bar, self.steps], spacing=theme.S4), expand=True),
            ], spacing=theme.S6, vertical_alignment=ft.CrossAxisAlignment.START),
        ]
        self._paint_steps()
        self.port_changed()

    def _option(self, value, label, detail, recommended=False):
        return ft.Container(
            ft.Row([ft.Radio(value=value),
                    ft.Column([ft.Row([ft.Text(label, font_family=theme.SEMIBOLD, size=15, color=ft.Colors.ON_SURFACE),
                                       *([theme.tag("Recommended")] if recommended else [])], spacing=theme.S2),
                               theme.muted(detail, size=13)], spacing=2, expand=True)],
                   vertical_alignment=ft.CrossAxisAlignment.START),
            bgcolor=ft.Colors.SURFACE_CONTAINER, border_radius=theme.R_ROW, padding=theme.S3)

    def refresh(self):
        """Update only when this page is the one shown: patches for detached controls
        are dropped by the client ("unknown control"), and there is nothing to see anyway."""
        body = getattr(self.app, "body", None)
        if body is not None and body.content is self:
            self.update()

    def _chosen(self, e=None):
        self.choice = self.options.value
        self.current = -1
        self.result.value = ""
        self._paint_steps()
        self.refresh()

    # ---- the steps

    def _paint_steps(self, failed=False, finished=False):
        rows = []
        for index, (label, detail, _) in enumerate(PLANS[self.choice]["steps"]):
            if finished or index < self.current:
                icon = ft.Icon(ft.Icons.CHECK_CIRCLE_ROUNDED, color=ft.Colors.PRIMARY, size=24)
            elif index == self.current and failed:
                icon = ft.Icon(ft.Icons.ERROR_ROUNDED, color=ft.Colors.ERROR, size=24)
            elif index == self.current:
                icon = ft.Container(ft.ProgressRing(width=18, height=18, stroke_width=2.5),
                                    width=24, height=24, alignment=ft.Alignment.CENTER)
            else:
                icon = ft.Container(theme.mono(str(index + 1), size=12), width=24, height=24,
                                    border=ft.Border.all(1.5, ft.Colors.OUTLINE_VARIANT), border_radius=12,
                                    alignment=ft.Alignment.CENTER)
            now = index == self.current and not finished
            rows.append(ft.Container(ft.Row([
                icon,
                ft.Column([ft.Text(label, font_family=theme.SEMIBOLD if now else theme.MEDIUM, size=15,
                                   color=ft.Colors.ON_SURFACE if now or index > self.current or finished
                                   else ft.Colors.ON_SURFACE_VARIANT),
                           theme.muted(detail, size=13)], spacing=0, expand=True),
            ], spacing=theme.S4), padding=ft.Padding.symmetric(vertical=theme.S2)))
        self.steps.controls = rows

    def _step_reached(self, text):
        for index, (_, _, start) in enumerate(PLANS[self.choice]["steps"]):
            if text.lower().startswith(start) and index > self.current:
                self.current = index
                self._paint_steps()

    # ---- the port

    def port_changed(self):
        reason = self.app.port_reason() if not self.run else None
        self.start_button.disabled = bool(reason) or self.run is not None
        self.start_button.tooltip = "Build the firmware and put it on the robot"
        # said next to the button; the mirror or the logs are stopped on demand (start)
        self.reason.value = reason or (f"{self.app.busy} stops during the update." if self.app.interruptible()
                                       and not self.run else "")
        self.options.disabled = self.run is not None
        self.refresh()

    # ---- running

    def cancel_run(self, e=None):
        if self.run:
            self.cancelled = True
            self.run.cancel()

    async def start(self):
        if self.run:
            return
        if self.app.interruptible():  # the mirror or the logs use the port: ask first
            self._confirm_stop()
            return
        await self._run_update()

    def _confirm_stop(self):
        busy = self.app.busy
        what = ("Bernard stops showing your music while it updates, and starts again after."
                if busy.startswith("Showing") else "Listening to the boards stops while Bernard updates.")

        def go(e):
            self.app.page.pop_dialog()
            self.app.page.run_task(self._run_update)

        self.app.page.show_dialog(ft.AlertDialog(
            title=ft.Text("Stop and update?", font_family=theme.DISPLAY, size=24),
            content=ft.Column([theme.body(what), theme.muted("The robot restarts during the update.", size=14)],
                              tight=True, spacing=theme.S2, width=440),
            actions=[theme.quiet_button("Not now", on_click=lambda e: self.app.page.pop_dialog()),
                     theme.primary_button("Stop and update", ft.Icons.SYSTEM_UPDATE_ALT_ROUNDED, on_click=go)],
            bgcolor=ft.Colors.SURFACE_CONTAINER, shape=ft.RoundedRectangleBorder(radius=theme.R_CARD)))

    async def _run_update(self):
        plan = PLANS[self.choice]
        taken, previous = await self.app.take_port(plan["title"], holder=self)  # not stoppable by others
        if not taken:
            return
        resume = previous if previous is self.app.pages[0] else None  # the mirror comes back after
        self.run = Run(["--port", self.app.port, *plan["args"]])
        self.cancelled = False
        self.current = 0
        self.bar.visible, self.bar.value = True, None  # moving until the first progress
        self.cancel.visible = True
        self.result.value = ""
        self._paint_steps()
        self.port_changed()
        self.app.activity(f"{plan['title']}...", "busy")
        error = None
        run = self.run
        try:
            async for event in run.events():
                if event["event"] == "progress":
                    self.bar.value = event["progress"] / 100
                    self._step_reached(event.get("step", ""))
                elif event["event"] == "error":
                    error = event
                self.refresh()
        finally:
            self.run = None
            if not self.app.gone():  # the window may have closed under us
                self.cancel.visible = False
                self.bar.visible = False
                self.app.release()
        if self.app.gone():
            return
        if run.ok:
            self._paint_steps(finished=True)
            self.result.value = "Bernard is up to date."
            self.app.rest()
            self.app.react("heart")
            self.app.notify("Bernard is up to date")
            if resume is not None:
                self.app.page.run_task(resume.connect)
        elif self.cancelled:
            self._paint_steps(failed=True)
            # say what was left: flashing the bonus puts the relay on the main board first
            self.result.value = ("Cancelled. The main board may still be the relay: update again to restore it."
                                 if plan["args"][1] == "bonus"
                                 else "Cancelled. Update the main board again before using Bernard.")
            self.app.activity("Update cancelled.", "sad")
        else:
            self._paint_steps(failed=True)
            self.result.value = "The update did not finish."
            self.app.show_error("The update did not finish", error, run.stderr)
        self.port_changed()
