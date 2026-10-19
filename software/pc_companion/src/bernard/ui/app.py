"""Bernard desktop app (Flet). Front-end only: see ARCHITECTURE.md, "UI contract",
and UI_DESIGN.md.

The window: a sidebar (the robot's face and what it is doing, the one
"Connect to Bernard" button, the pages, the USB port) and the page shown. The
connection (connection.py) does everything: the Player and the Logs pages only
show what it hears. The eyes and the line under the name always say what the
app is doing; one command at a time uses the port, and an update pauses the
connection and connects again after."""
import asyncio
from pathlib import Path

import flet as ft

from bernard.ui import theme
from bernard.ui.connection import CONNECTING, ON, Connection
from bernard.ui.eyes import Eyes
from bernard.ui.pages.logs import LogsPage
from bernard.ui.pages.music import MusicPage
from bernard.ui.pages.player import PlayerPage
from bernard.ui.pages.update import UpdatePage
from bernard.ui.runner import Run

ASSETS = Path(__file__).with_name("assets")
NAV = (  # label, icon, selected icon
    ("Player", ft.Icons.PLAY_CIRCLE_OUTLINE, ft.Icons.PLAY_CIRCLE),
    ("Music card", ft.Icons.SD_CARD_OUTLINED, ft.Icons.SD_CARD),
    ("Update", ft.Icons.SYSTEM_UPDATE_ALT_OUTLINED, ft.Icons.SYSTEM_UPDATE_ALT),
    ("Logs", ft.Icons.NOTES_OUTLINED, ft.Icons.NOTES),
)


class App:
    def __init__(self, page: ft.Page, port):
        self.page = page
        self.port = port
        self.busy = None  # what uses the port now, in the user's words
        self._stop = None  # how to stop it, when it may be stopped
        self.holder = None  # the page using it
        self._free = asyncio.Event()
        self._free.set()
        theme.setup(page)
        page.title = "Bernard"
        page.padding = 0
        page.bgcolor = ft.Colors.SURFACE
        page.window.min_width, page.window.min_height = 980, 660
        page.on_keyboard_event = self.key

        self.connection = Connection(self)
        # the one that starts pauses the other (the robot's SD card or this PC's player): off
        # by default, a video and the robot's music may well play together
        self.one_at_a_time = False
        self.eyes = Eyes(dot=7, gap=3)
        self.connect_button = theme.primary_button("Connect to Bernard", ft.Icons.CABLE_ROUNDED,
                                                   self._connect_clicked, width=212)
        self.status = theme.muted("Resting. Plug me in with the USB cable.", size=13)
        self.nav = [self._nav_item(i) for i in range(len(NAV))]
        self.ports = ft.Dropdown(
            value=port, options=[ft.DropdownOption(key=port, text=port)], dense=True,
            text_style=ft.TextStyle(font_family=theme.MONO, size=13), border_radius=theme.R_ROW,
            border_color=ft.Colors.OUTLINE_VARIANT, filled=True, fill_color=ft.Colors.SURFACE_CONTAINER,
            on_select=self.port_chosen, expand=True, tooltip="The robot's USB port")
        self.find_ports = ft.IconButton(ft.Icons.REFRESH, tooltip="Look for the robot's port again",
                                        icon_color=ft.Colors.ON_SURFACE_VARIANT,
                                        on_click=lambda e: self.page.run_task(self.refresh_ports))

        self.pages = [PlayerPage(self), MusicPage(self), UpdatePage(self), LogsPage(self)]
        self.selected = 0
        self._paint_nav()
        self.body = ft.Container(self.pages[0], expand=True,
                                 padding=ft.Padding.only(left=40, right=40, top=36, bottom=28))
        sidebar = ft.Container(
            ft.Column([
                ft.Container(self.eyes, alignment=ft.Alignment.CENTER),
                ft.Column([ft.Text("Bernard", font_family=theme.DISPLAY, size=28, color=ft.Colors.ON_SURFACE),
                           self.status], spacing=2),
                self.connect_button,
                ft.Container(height=theme.S2),
                ft.Column(self.nav, spacing=theme.S1),
                ft.Container(expand=True),
                ft.Column([theme.muted("USB port", size=12),
                           ft.Row([self.ports, self.find_ports], spacing=theme.S1)], spacing=theme.S1),
            ], spacing=theme.S4, expand=True),
            width=252, bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
            padding=ft.Padding.only(left=20, right=20, top=24, bottom=20))
        page.add(ft.Row([sidebar, self.body], expand=True, spacing=0,
                        vertical_alignment=ft.CrossAxisAlignment.STRETCH))
        self._paint_connect()
        self.eyes.react("smile")
        page.run_task(self.refresh_ports)

    # ---- navigation

    def _nav_item(self, index):
        label, icon, _ = NAV[index]
        return ft.TextButton(
            content=self._nav_content(index, False), on_click=lambda e, i=index: self.go_to(i),
            tooltip=f"{label} (Ctrl+{index + 1})", width=212,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=theme.R_ROW),
                                 padding=ft.Padding.symmetric(horizontal=12, vertical=12),
                                 alignment=ft.Alignment.CENTER_LEFT,
                                 overlay_color=ft.Colors.with_opacity(0.06, ft.Colors.ON_SURFACE)))

    def _nav_content(self, index, selected):
        label, icon, selected_icon = NAV[index]
        color = ft.Colors.PRIMARY if selected else ft.Colors.ON_SURFACE_VARIANT  # the top light marks where you are
        return ft.Row([ft.Icon(selected_icon if selected else icon, size=22, color=color),
                       ft.Text(label, font_family=theme.SEMIBOLD if selected else theme.MEDIUM, size=15,
                               color=ft.Colors.ON_SURFACE if selected else ft.Colors.ON_SURFACE_VARIANT)],
                      spacing=theme.S3)

    def _paint_nav(self):
        for index, item in enumerate(self.nav):
            selected = index == self.selected
            item.content = self._nav_content(index, selected)
            item.style.bgcolor = ft.Colors.SURFACE_CONTAINER if selected else ft.Colors.TRANSPARENT

    def go_to(self, index):
        self.selected = index
        page = self.pages[index]
        self.body.content = page
        self._paint_nav()
        self.page.update()
        on_show = getattr(page, "on_show", None)
        if on_show:
            self.page.run_task(on_show)  # e.g. Music looks for the card at once

    def key(self, e: ft.KeyboardEvent):
        if (e.ctrl or e.meta) and e.key in ("1", "2", "3", "4"):
            self.go_to(int(e.key) - 1)
        elif e.key == " " and self.body.content is self.pages[0]:
            self.page.run_task(self.connection.send, "playpause")  # space: play / pause

    # ---- the face and the line under the name

    def activity(self, text, mood="idle"):
        self.status.value = text
        self.eyes.set_mood(mood)
        self._update()

    def react(self, reaction):
        self.eyes.react(reaction)

    def rest(self):
        self.activity(f"Resting on {self.port}." if self.port else "Resting. Plug me in with the USB cable.")

    # ---- the port: one command at a time (UI contract)

    def acquire(self, title, stop=None, holder=None):
        """The port for `title`. `stop`: a coroutine function that ends this use
        (the mirror, the logs: another page may take the port over), None for
        what must not be cut (an update)."""
        if self.busy:
            self.notify(f"Wait a moment: {self.busy.lower()}.")
            return False
        self.busy, self._stop, self.holder = title, stop, holder
        self._free.clear()
        self.ports.disabled = self.find_ports.disabled = True
        self._port_changed()
        return True

    def release(self):
        self.busy, self._stop, self.holder = None, None, None
        self._free.set()
        self.ports.disabled = self.find_ports.disabled = False
        self._port_changed()

    def interruptible(self):
        """The port is used by something another page may stop (the mirror, the logs)."""
        return bool(self.busy and self._stop)

    async def take_port(self, title, stop=None, holder=None):
        """The port for `title`, stopping what uses it if that may be stopped.
        Returns (taken, the page that had it)."""
        previous = self.holder
        if self.busy:
            if not self._stop:
                self.notify(f"Wait a moment: {self.busy.lower()}.")
                return False, None
            await self._stop()
            try:
                await asyncio.wait_for(self._free.wait(), 10)
            except asyncio.TimeoutError:
                self.notify(f"{self.busy} did not stop: try again.")
                return False, None
        return self.acquire(title, stop, holder), previous

    def port_reason(self):
        """Why the port actions are greyed out now (said next to them), or None:
        only an update blocks; the mirror and the logs are taken over."""
        return f"Wait: {self.busy[:1].lower() + self.busy[1:]}." if self.busy and not self._stop else None

    # ---- the connection: one button, it does everything

    def connect(self):
        self.page.run_task(self.connection.connect)

    def _connect_clicked(self, e=None):
        self.page.run_task(self.connection.disconnect if self.connection.run else self.connection.connect)

    def connection_changed(self, state):
        """The connection started, answered or ended: the button, the line under
        the name, and every page."""
        if state == CONNECTING:
            self.activity("Saying hello...", "busy")
        elif state == ON:
            self.activity(f"Connected on {self.port}.", "idle")
            self.react("smile")
        elif self.connection.paused:
            self.activity("Paused for the update.", "busy")
        elif not self.busy:
            self.rest()
        for page in self.pages:
            changed = getattr(page, "connection_changed", None)
            if changed:
                changed(state)
        self._paint_connect()
        self._update()

    def _paint_connect(self):
        button, state = self.connect_button, self.connection.state
        updating = self.busy and not self._stop  # an update has the port
        if updating:
            theme.set_label(button, "Updating...", ft.Icons.HOURGLASS_TOP_ROUNDED)
        elif state == CONNECTING:
            theme.set_label(button, "Connecting... (cancel)", ft.Icons.CLOSE_ROUNDED)
        elif state == ON:
            theme.set_label(button, "Disconnect", ft.Icons.LINK_OFF_ROUNDED)
        else:
            theme.set_label(button, "Connect to Bernard", ft.Icons.CABLE_ROUNDED)
        button.disabled = bool(updating)
        on = state != "off"  # connected: a quieter button, the amber is for what plays
        button.style.bgcolor = {ft.ControlState.DEFAULT: ft.Colors.SURFACE_CONTAINER_HIGH if on else ft.Colors.PRIMARY,
                                ft.ControlState.DISABLED: ft.Colors.SURFACE_CONTAINER_HIGH}
        button.style.color = {ft.ControlState.DEFAULT: ft.Colors.ON_SURFACE if on else ft.Colors.ON_PRIMARY,
                              ft.ControlState.DISABLED: ft.Colors.ON_SURFACE_VARIANT}

    def set_one_at_a_time(self, on):
        self.one_at_a_time = on
        self.page.run_task(self.connection.send, f"one-at-a-time {'on' if on else 'off'}")

    def on_robot_state(self, event):
        """A state from the robot (the PC's music, its own SD card music, the card): to the Player."""
        self.pages[0].robot_state(event)

    def hear(self, event):
        """A line from the boards: to the Logs page."""
        self.pages[3].hear(event)

    def _port_changed(self):
        self._paint_connect()
        for page in self.pages:
            changed = getattr(page, "port_changed", None)
            if changed:
                changed()
        self._update()

    def port_chosen(self, e=None):
        self.port = self.ports.value
        self.rest()

    async def refresh_ports(self):
        found = []
        async for event in Run(["ports"]).events():
            if event.get("event") == "state" and event.get("name") == "port":
                found.append(event)
        if self.gone():
            return
        options = [ft.DropdownOption(key=p["path"], text=p["path"] + ("  · robot" if p["robot"] else ""))
                   for p in found]
        paths = [p["path"] for p in found]
        if self.port not in paths:
            robot = next((p["path"] for p in found if p["robot"]), None)
            if robot or paths:
                self.port = robot or paths[0]  # the robot's CH340 when it is there
            else:
                options.append(ft.DropdownOption(key=self.port, text=self.port))
        self.ports.options = options
        self.ports.value = self.port
        if not self.busy:
            self.rest() if paths else self.activity("Resting. Plug me in with the USB cable.", "asleep")
        self._update()

    # ---- messages

    def gone(self):
        """True once the window has closed: updates would raise, nothing left to show."""
        try:
            self.page.session
            return False
        except RuntimeError:
            return True

    def _update(self):
        if not self.gone():
            self.page.update()

    def notify(self, text):
        self.page.show_dialog(ft.SnackBar(ft.Text(text, font_family=theme.MEDIUM, color=ft.Colors.ON_INVERSE_SURFACE),
                                          bgcolor=ft.Colors.INVERSE_SURFACE, behavior=ft.SnackBarBehavior.FLOATING,
                                          width=440,
                                          shape=ft.RoundedRectangleBorder(radius=theme.R_ROW)))

    def show_error(self, title, event, details):
        """A failed task: what went wrong in plain words, the hint as the next step,
        the raw details one click away."""
        text = (event or {}).get("text", "Something went wrong.")
        hint = (event or {}).get("hint")
        details_box = ft.Container(
            ft.Column([ft.Text(details.strip() if details and details.strip() else "No details were given.",
                               selectable=True, font_family=theme.MONO, size=12, color=ft.Colors.ON_SURFACE_VARIANT)],
                      scroll=ft.ScrollMode.AUTO),
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOW, border_radius=theme.R_ROW, padding=theme.S3, visible=False,
            height=180)

        def show_details(e):
            details_box.visible = True
            self.page.update()

        def close(e):
            self.page.pop_dialog()
            if not self.busy:
                self.rest()

        self.activity(title + ".", "sad")
        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text(title, font_family=theme.DISPLAY, size=24),
            content=ft.Column([theme.body(text[:1].upper() + text[1:]),
                               *([theme.muted(hint[:1].upper() + hint[1:] + ("" if hint[-1] in ".?!)" else "."))]
                                 if hint else []),
                               details_box], tight=True, spacing=theme.S3, width=480),
            actions=[theme.quiet_button("Show details", on_click=show_details),
                     theme.primary_button("Close", on_click=close)],
            bgcolor=ft.Colors.SURFACE_CONTAINER, shape=ft.RoundedRectangleBorder(radius=theme.R_CARD)))


def run(port):
    ft.run(lambda page: App(page, port), assets_dir=str(ASSETS))
