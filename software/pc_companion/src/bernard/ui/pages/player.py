"""Player page: the music playing on this PC, shown on Bernard's screen.

`bernard --json main mpris` (the runner): the player followed (Spotify,
Firefox...) is mirrored on the robot and here; the robot's buttons, and this
page's controls, act on it (playpause | next | prev | vol N on stdin). What
the page shows always comes from the command's state events, never guessed.
"""
import asyncio
import os

import flet as ft

from bernard.ui import theme
from bernard.ui.eyes import NOTE, dot_art
from bernard.ui.runner import Run

COVER = 272


class PlayerPage(ft.Column):
    def __init__(self, app):
        super().__init__(spacing=theme.S6, expand=True, scroll=ft.ScrollMode.AUTO)
        self.app = app
        self.run = None
        self.quit_sent = False
        self.playing = False
        self.heard = False
        self.taken_over = False
        self.dragging = False  # the volume slider is held: the robot's value waits

        self.mirror = theme.primary_button("Show on Bernard", ft.Icons.CAST, self._mirror_clicked)
        self.where = theme.muted("", size=13)

        # the cover: the player's art, or a quiet placeholder
        self.cover_image = ft.Image(src="", width=COVER, height=COVER, fit=ft.BoxFit.COVER,
                                    border_radius=14, visible=False, gapless_playback=True,
                                    error_content=ft.Container())
        self.cover = ft.Container(
            ft.Stack([ft.Container(dot_art(NOTE, dot=11, gap=5), alignment=ft.Alignment.CENTER,
                                   width=COVER, height=COVER),
                      self.cover_image]),
            width=COVER, height=COVER, border_radius=14, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS)

        self.source = theme.tag("Not showing")
        self.title = theme.display("Nothing playing yet", max_lines=2, overflow=ft.TextOverflow.ELLIPSIS)
        self.artist = ft.Text("", font_family=theme.MEDIUM, size=18, color=ft.Colors.ON_SURFACE,
                              max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, visible=False)
        self.album = theme.muted("", size=15, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, visible=False)
        self.hint = theme.muted("Press Show on Bernard: the music playing on this computer appears on "
                                "the robot's screen, and its buttons start to control it.", size=15)

        self.bar = ft.ProgressBar(value=0, bar_height=6, border_radius=3, year_2023=True)  # one continuous bar
        self.elapsed = theme.mono("0:00")
        self.total = theme.mono("0:00")
        self.progress = ft.Column([self.bar, ft.Row([self.elapsed, self.total],
                                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN)],
                                  spacing=theme.S2, visible=False)

        self.previous = self._transport(ft.Icons.SKIP_PREVIOUS_ROUNDED, "Previous track", "prev")
        self.next = self._transport(ft.Icons.SKIP_NEXT_ROUNDED, "Next track", "next")
        self.play = ft.IconButton(
            ft.Icons.PLAY_ARROW_ROUNDED, icon_size=38, tooltip="Play or pause (Space)",
            on_click=lambda e: self.app.page.run_task(self.toggle),
            style=ft.ButtonStyle(shape=ft.CircleBorder(), padding=16,
                                 bgcolor={ft.ControlState.DEFAULT: ft.Colors.PRIMARY,
                                          ft.ControlState.DISABLED: ft.Colors.SURFACE_CONTAINER_HIGH},
                                 icon_color={ft.ControlState.DEFAULT: ft.Colors.ON_PRIMARY,
                                             ft.ControlState.DISABLED: ft.Colors.ON_SURFACE_VARIANT}))
        self.volume = ft.Slider(min=0, max=255, value=128, expand=True,
                                on_change_start=self._drag_start, on_change_end=self._volume_set)
        self.controls_row = ft.Row([
            ft.Row([self.previous, self.play, self.next], spacing=theme.S2,
                   vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Container(width=theme.S6),
            ft.Row([ft.Icon(ft.Icons.VOLUME_DOWN_ROUNDED, color=ft.Colors.ON_SURFACE_VARIANT), self.volume,
                    ft.Icon(ft.Icons.VOLUME_UP_ROUNDED, color=ft.Colors.ON_SURFACE_VARIANT)],
                   spacing=0, expand=True, tooltip="The player's volume, like the robot's knob"),
        ], vertical_alignment=ft.CrossAxisAlignment.CENTER)

        self.card_state = ft.Row([ft.Icon(ft.Icons.SD_CARD_OUTLINED, size=18, color=ft.Colors.ON_SURFACE_VARIANT),
                                  theme.muted("", size=13)], spacing=theme.S2, visible=False)

        details = ft.Column([
            self.source,
            ft.Column([self.title, self.artist, self.album, self.hint], spacing=theme.S1),
            ft.Container(expand=True),
            self.progress,
        ], spacing=theme.S3, expand=True)
        self.now = theme.card(ft.Column([
            ft.Row([self.cover, details], spacing=theme.S8, vertical_alignment=ft.CrossAxisAlignment.STRETCH,
                   height=COVER),
            ft.Divider(height=1),
            self.controls_row,
        ], spacing=theme.S6), padding=theme.S8)

        self.controls = [
            ft.Row([theme.page_header("Player", "What plays on this computer, on Bernard's screen."),
                    ft.Column([self.mirror, self.where], spacing=theme.S1,
                              horizontal_alignment=ft.CrossAxisAlignment.END)],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN, vertical_alignment=ft.CrossAxisAlignment.START),
            self.now,
            self.card_state,
        ]
        self._enable()

    def _transport(self, icon, tooltip, command):
        return ft.IconButton(icon, icon_size=34, tooltip=tooltip, icon_color=ft.Colors.ON_SURFACE,
                             on_click=lambda e: self.app.page.run_task(self.send, command))

    def refresh(self):
        """Update only when this page is the one shown: patches for detached controls
        are dropped by the client ("unknown control"), and there is nothing to see anyway."""
        if self.app.body.content is self:
            self.update()

    # ---- states

    def _enable(self):
        connected = self.run is not None
        reason = None if connected else "Press Show on Bernard first"
        for control in (self.previous, self.play, self.next, self.volume):
            control.disabled = not connected
        self.controls_row.tooltip = reason
        busy = self.app.port_reason() if not connected else None
        self.mirror.disabled = bool(busy)
        self.mirror.tooltip = ("Stop showing this computer's music on the robot" if connected
                               else "Show this computer's music on the robot's screen")
        if not connected:  # said next to the button: a disabled button shows no tooltip
            self.where.value = busy or ""
        if connected:
            theme.set_label(self.mirror, "Stop showing", ft.Icons.CANCEL_PRESENTATION)
            self.mirror.style.bgcolor = {ft.ControlState.DEFAULT: ft.Colors.SURFACE_CONTAINER_HIGH}
            self.mirror.style.color = {ft.ControlState.DEFAULT: ft.Colors.ON_SURFACE}
        else:
            theme.set_label(self.mirror, "Show on Bernard", ft.Icons.CAST)
            self.mirror.style.bgcolor = {ft.ControlState.DEFAULT: ft.Colors.PRIMARY,
                                         ft.ControlState.DISABLED: ft.Colors.SURFACE_CONTAINER_HIGH}
            self.mirror.style.color = {ft.ControlState.DEFAULT: ft.Colors.ON_PRIMARY,
                                       ft.ControlState.DISABLED: ft.Colors.ON_SURFACE_VARIANT}

    def port_changed(self):
        self._enable()
        self.refresh()

    def _show_nothing(self, title, hint):
        self.title.value = title
        self.artist.value = self.album.value = ""
        self.artist.visible = self.album.visible = False  # no empty lines between the title and the hint
        self.hint.value = hint
        self.hint.visible = True
        self.progress.visible = False
        self.cover_image.visible = False

    # ---- the mirror

    def _mirror_clicked(self, e=None):
        self.app.page.run_task(self.disconnect if self.run else self.connect)

    async def connect(self):
        if self.run:
            return
        taken, _ = await self.app.take_port("Showing the music on Bernard", stop=self.stop_and_wait, holder=self)
        if not taken:
            return
        self.run = Run(["main", "--port", self.app.port, "mpris"])
        self._ended = asyncio.Event()
        self.taken_over = False  # stopped by another page (an update, the logs)
        self.quit_sent = False
        self._enable()
        self.source.content.value = "Connecting"
        self._show_nothing("Saying hello to Bernard", "Opening the USB port. The robot restarts once.")
        self.where.value = f"On {self.app.port}"
        self.app.activity("Connecting...", "busy")
        self.app.logs_through("the Player")  # the board's lines reach the Logs page meanwhile
        self.refresh()
        error = None
        run = self.run
        self.heard = False  # any state: the robot was reached
        try:
            async for event in run.events():
                if event["event"] == "state":
                    self.heard = True
                    self._state(event)
                elif event["event"] == "log":
                    self.app.hear(event)
                    continue  # nothing changed here
                elif event["event"] == "error":
                    error = event
                if not self.app.gone():
                    self.refresh()
        finally:
            self.run = None
            self._ended.set()
            if not self.app.gone():  # the window may have closed under us
                self.app.logs_through(None)
                self.app.release()
        if self.app.gone():
            return
        self.playing = False
        self.play.icon = ft.Icons.PLAY_ARROW_ROUNDED
        self.source.content.value = "Not showing"
        self.where.value = ""
        self._enable()
        if run.ok and self.taken_over:
            # only an update takes the port from the mirror (the logs go live through it)
            self._show_nothing("Paused during the update", "The music comes back here when Bernard is up to date.")
        elif run.ok:
            self._show_nothing("Nothing playing yet", "Bernard is not showing this computer's music. "
                                                      "Press Show on Bernard to start again.")
            self.app.rest()
        elif self.heard:
            self._show_nothing("Bernard stopped listening", "The connection ended. Check the cable, "
                                                            "then press Show on Bernard.")
            self.app.show_error("Bernard stopped listening", error, run.stderr)
        else:
            self._show_nothing("Bernard did not answer", "Check that the robot is plugged in and the "
                                                         "USB port is right, then press Show on Bernard.")
            self.app.show_error("Bernard did not answer", error, run.stderr)
        self.refresh()

    async def stop_and_wait(self):
        """Another page takes the port (an update, the logs): stop, and return once stopped."""
        if not self.run:
            return
        ended = self._ended
        self.taken_over = True
        await self.disconnect()
        try:
            await asyncio.wait_for(ended.wait(), 5)
        except asyncio.TimeoutError:
            if self.run:
                self.run.cancel()
            await ended.wait()

    async def disconnect(self):
        if not self.run:
            return
        if not self.quit_sent:  # ask the command to stop; click again to force it
            self.quit_sent = True
            theme.set_label(self.mirror, "Stopping...", ft.Icons.HOURGLASS_TOP)
            self.refresh()
            await self.run.send("quit")
        else:
            self.run.cancel()

    # ---- controls (the same as the robot's buttons)

    async def send(self, command):
        if self.run:
            await self.run.send(command)
            if command in ("next", "prev"):
                self.app.react(command)

    async def toggle(self):
        await self.send("playpause")

    def _drag_start(self, e=None):
        self.dragging = True

    async def _volume_set(self, e=None):
        self.dragging = False
        await self.send(f"vol {int(self.volume.value)}")

    # ---- what the command says

    def _state(self, event):
        if event["name"] == "music":
            self._music(event)
        elif event["name"] == "card":
            self.card_state.visible = True
            self.card_state.controls[1].value = ("The bonus board has its SD card" if event["inserted"]
                                                 else "The bonus board has no SD card")

    def _music(self, event):
        status = event.get("status", "none")
        player = (event.get("player") or "").capitalize()
        self.playing = status == "playing"
        self.play.icon = ft.Icons.PAUSE_ROUNDED if self.playing else ft.Icons.PLAY_ARROW_ROUNDED
        if not event.get("title") and status in ("none", "stopped"):
            self.source.content.value = "Waiting for music"
            self._show_nothing("Nothing playing yet", "Start some music on this computer: Spotify, a "
                                                      "browser, any player. Bernard follows the last one started.")
            self.app.activity("Showing nothing yet.", "idle")
            return
        self.source.content.value = f"{player or 'Player'} · {'playing' if self.playing else 'paused'}"
        self.title.value = event.get("title") or "Untitled"
        self.artist.value = event.get("artist", "")
        self.album.value = event.get("album", "")
        self.artist.visible = bool(self.artist.value)
        self.album.visible = bool(self.album.value) and self.album.value != self.title.value
        self.hint.visible = False
        art = event.get("art", "")
        self.cover_image.visible = bool(art) and (art.startswith("http") or os.path.exists(art))
        if self.cover_image.visible and self.cover_image.src != art:
            self.cover_image.src = art
        duration = event.get("duration") or 0
        position = min(event.get("position") or 0, duration) if duration else 0
        self.progress.visible = duration > 0
        self.bar.value = position / duration if duration else 0
        self.elapsed.value = theme.clock(position)
        self.total.value = theme.clock(duration)
        if event.get("volume") is not None and not self.dragging:
            self.volume.value = event["volume"]
        self.app.activity(f"Showing {player or 'the music'}." if self.playing else "Paused.",
                          "happy" if self.playing else "idle")
