"""Robot page: the PC's player, mirrored on the robot's screen.

`bernard --json main mpris` (the runner): what plays on the PC is shown here
and on the robot's screen; the robot's buttons, and this page's controls,
act on that player (playpause | next | prev | vol N on stdin). The card
indicator follows the bonus's SD card events."""
import flet as ft

from bernard.ui.runner import Run


class RobotPage(ft.Column):
    def __init__(self, app):
        super().__init__(spacing=16, expand=True)
        self.app = app
        self.run = None
        self.quit_sent = False
        self.connect = ft.FilledButton(
            "Connect", icon=ft.Icons.CABLE,
            tooltip="Mirror the PC's player on the robot's screen",
            on_click=lambda e: self.app.page.run_task(self.connect_robot))
        self.disconnect = ft.OutlinedButton(
            "Disconnect", icon=ft.Icons.LINK_OFF, visible=False,
            on_click=lambda e: self.app.page.run_task(self.disconnect_robot))
        self.title = ft.Text("Nothing heard yet.", theme_style=ft.TextThemeStyle.TITLE_LARGE)
        self.artist = ft.Text("", theme_style=ft.TextThemeStyle.BODY_LARGE)
        self.bar = ft.ProgressBar(value=0, visible=False)
        self.bar_text = ft.Text("", size=12)
        self.toggle = ft.IconButton(
            ft.Icons.PLAY_ARROW, tooltip="Play or pause", disabled=True,
            on_click=lambda e: self.app.page.run_task(self.send, "playpause"))
        self.next = ft.IconButton(
            ft.Icons.SKIP_NEXT, tooltip="Next track", disabled=True,
            on_click=lambda e: self.app.page.run_task(self.send, "next"))
        self.previous = ft.IconButton(
            ft.Icons.SKIP_PREVIOUS, tooltip="Previous track", disabled=True,
            on_click=lambda e: self.app.page.run_task(self.send, "prev"))
        self.volume = ft.Slider(min=0, max=255, divisions=255, value=120, disabled=True,
                                tooltip="The player's volume",
                                on_change_end=lambda e: self.app.page.run_task(self.volume_changed))
        self.card_icon = ft.Icon(ft.Icons.SD_CARD)
        self.card_text = ft.Text("SD card: unknown")
        self.status = ft.Text("")
        self.controls = [
            ft.Text("Robot", theme_style=ft.TextThemeStyle.HEADLINE_SMALL),
            ft.Text("The PC's player is mirrored on the robot's screen; "
                    "the robot's buttons control it too."),
            ft.Row([self.connect, self.disconnect], spacing=8),
            self.status,
            ft.Card(content=ft.Container(
                ft.Column([self.title, self.artist, self.bar, self.bar_text]),
                padding=16)),
            ft.Row([self.previous, self.toggle, self.next],
                   alignment=ft.MainAxisAlignment.CENTER, spacing=24),
            ft.Row([ft.Text("Volume"), self.volume], spacing=8),
            ft.Row([self.card_icon, self.card_text], spacing=8),
        ]

    def refresh(self):
        """Update only when this page is the one shown: patches for detached controls
        are dropped by the client ("unknown control"), and there is nothing to see anyway."""
        if self.app.body.content is self:
            self.update()

    def set_connected(self, connected, busy=False):
        self.connect.disabled = busy or connected
        self.disconnect.visible = connected
        for control in (self.toggle, self.next, self.previous, self.volume):
            control.disabled = not connected
        self.status.value = f"Mirroring on {self.app.port}..." if connected else ""
        self.refresh()

    async def connect_robot(self):
        if not self.app.acquire("mirroring the PC's player"):
            return
        self.run = Run(["main", "--port", self.app.port, "mpris"])
        self.quit_sent = False
        self.set_connected(True)
        error = None
        try:
            async for event in self.run.events():
                if event["event"] == "state":
                    self._state(event)
                elif event["event"] == "error":
                    error = event
                if not self.app.gone():
                    self.refresh()
        finally:
            if not self.app.gone():  # the window may have closed under us
                self.set_connected(False)
                self.app.release()
        if self.app.gone():
            return
        if not self.run.ok:
            self.status.value = "The connection ended with an error."
            self.refresh()
            self.app.show_error("Mirroring failed", error, self.run.stderr)

    async def disconnect_robot(self):
        if not self.run:
            return
        if not self.quit_sent:  # ask the command to stop; click again to force it
            self.quit_sent = True
            await self.run.send("quit")
        else:
            self.run.cancel()

    async def send(self, command):
        if self.run:
            await self.run.send(command)

    async def volume_changed(self):
        if self.run:
            await self.run.send(f"vol {int(self.volume.value)}")

    def _state(self, event):
        if event["name"] == "music":
            self.title.value = event["title"] or "No music"
            self.artist.value = event["artist"]
            playing = event["status"] == "playing"
            self.toggle.icon = ft.Icons.PAUSE if playing else ft.Icons.PLAY_ARROW
            duration = event["duration"]
            self.bar.visible = duration > 0
            self.bar.value = event["position"] / duration if duration else 0
            self.bar_text.value = f"{event['position']} / {duration} s"
            if event.get("volume") is not None:
                self.volume.value = event["volume"]
        elif event["name"] == "card":
            self.card_text.value = "SD card" if event["inserted"] else "No SD card"
            self.card_icon.name = ft.Icons.SD_CARD if event["inserted"] else ft.Icons.SD_CARD_ALERT
