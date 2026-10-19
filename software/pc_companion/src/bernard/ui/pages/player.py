"""Player page: the music playing on this PC, shown on Bernard's screen.

A view of the connection (connection.py, `bernard --json main mpris`): the
player followed (Spotify, Firefox...) is mirrored on the robot and here; the
robot's buttons, and this page's controls, act on it. What the page shows
always comes from the robot's state events, never guessed.
"""
import os

import flet as ft

from bernard.ui import theme
from bernard.ui.connection import CONNECTING, ON
from bernard.ui.eyes import NOTE, dot_art

COVER = 272


class PlayerPage(ft.Column):
    def __init__(self, app):
        super().__init__(spacing=theme.S6, expand=True, scroll=ft.ScrollMode.AUTO)
        self.app = app
        self.state = "off"
        self.playing = False
        self.dragging = False  # the volume slider is held: the robot's value waits

        self.where = theme.mono("", size=12)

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

        self.source = theme.tag("Not connected")
        self.title = theme.display("", max_lines=2, overflow=ft.TextOverflow.ELLIPSIS)
        self.artist = ft.Text("", font_family=theme.MEDIUM, size=18, color=ft.Colors.ON_SURFACE,
                              max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, visible=False)
        self.album = theme.muted("", size=15, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, visible=False)
        self.hint = theme.muted("", size=15)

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
            ft.Row([theme.page_header("Player", "What plays on this computer, on Bernard's screen."), self.where],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN, vertical_alignment=ft.CrossAxisAlignment.START),
            self.now,
            self.card_state,
        ]
        self.connection_changed("off")

    def _transport(self, icon, tooltip, command):
        return ft.IconButton(icon, icon_size=34, tooltip=tooltip, icon_color=ft.Colors.ON_SURFACE,
                             on_click=lambda e: self.app.page.run_task(self.send, command))

    def refresh(self):
        """Update only when this page is the one shown: patches for detached controls
        are dropped by the client ("unknown control"), and there is nothing to see anyway."""
        body = getattr(self.app, "body", None)  # not yet while the app builds its pages
        if body is not None and body.content is self:
            self.update()

    # ---- the connection

    def connection_changed(self, state):
        self.state = state
        on = state == ON
        for control in (self.previous, self.play, self.next, self.volume):
            control.disabled = not on
        self.where.value = f"On {self.app.port}" if state != "off" else ""
        if state == CONNECTING:
            self.source.content.value = "Connecting"
            self._show_nothing("Saying hello to Bernard", "Opening the USB port. The robot restarts once.")
        elif on:
            self.source.content.value = "Waiting for music"
            self._show_nothing("Nothing playing yet", "Start some music on this computer: Spotify, a browser, "
                                                      "any player. Bernard follows the last one started.")
        else:
            self.playing = False
            self.play.icon = ft.Icons.PLAY_ARROW_ROUNDED
            self.source.content.value = "Not connected"
            if self.app.connection.paused:  # an update has the port: it connects again after
                self._show_nothing("Paused during the update", "Bernard connects again when it is up to date.")
            else:
                # the one button is in the sidebar, under the name
                self._show_nothing("Bernard is not connected", "Press Connect to Bernard, on the left: the music "
                                                               "playing on this computer shows on its screen, its "
                                                               "buttons control it, and the Logs hear both boards.")
        self.refresh()

    def port_changed(self):
        self.connection_changed(self.state)

    def _show_nothing(self, title, hint):
        self.title.value = title
        self.artist.value = self.album.value = ""
        self.artist.visible = self.album.visible = False  # no empty lines between the title and the hint
        self.hint.value = hint
        self.hint.visible = True
        self.progress.visible = False
        self.cover_image.visible = False

    # ---- controls (the same as the robot's buttons)

    async def send(self, command):
        await self.app.connection.send(command)
        if command in ("next", "prev") and self.state == ON:
            self.app.react(command)

    async def toggle(self):
        await self.send("playpause")

    def _drag_start(self, e=None):
        self.dragging = True

    async def _volume_set(self, e=None):
        self.dragging = False
        await self.send(f"vol {int(self.volume.value)}")

    # ---- what the robot says

    def robot_state(self, event):
        if event["name"] == "music":
            self._music(event)
        elif event["name"] == "card":
            self.card_state.visible = True
            self.card_state.controls[1].value = ("The bonus board has its SD card" if event["inserted"]
                                                 else "The bonus board has no SD card")
        self.refresh()

    def _music(self, event):
        status = event.get("status", "none")
        player = (event.get("player") or "").capitalize()
        self.playing = status == "playing"
        self.play.icon = ft.Icons.PAUSE_ROUNDED if self.playing else ft.Icons.PLAY_ARROW_ROUNDED
        if not event.get("title") and status in ("none", "stopped"):
            self.source.content.value = "Waiting for music"
            self._show_nothing("Nothing playing yet", "Start some music on this computer: Spotify, a browser, "
                                                      "any player. Bernard follows the last one started.")
            self.app.activity(f"Connected on {self.app.port}.", "idle")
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
