"""Bernard desktop app (Flet). Front-end only: see ARCHITECTURE.md, "UI contract",
and UI_DESIGN.md."""
import flet as ft

from bernard.ui.pages.update import UpdatePage

SEED_COLOR = ft.Colors.DEEP_PURPLE  # the robot's top light


class App:
    def __init__(self, page: ft.Page, port):
        self.page = page
        self.port = port
        self.busy = None  # title of the command using the port
        self.status = ft.Text(self.status_text(), size=12)
        self.pages = [
            self.placeholder("Robot", "What the robot plays, and its controls. Coming soon."),
            self.placeholder("Music", "Put music on the SD card. Coming soon."),
            UpdatePage(self),
            self.placeholder("Logs", "What the robot says. Coming soon."),
        ]
        self.body = ft.Container(self.pages[2], expand=True, padding=24)
        rail = ft.NavigationRail(
            selected_index=2, label_type=ft.NavigationRailLabelType.ALL, on_change=self.go,
            destinations=[
                ft.NavigationRailDestination(icon=ft.Icons.SMART_TOY_OUTLINED, selected_icon=ft.Icons.SMART_TOY, label="Robot"),
                ft.NavigationRailDestination(icon=ft.Icons.LIBRARY_MUSIC_OUTLINED, selected_icon=ft.Icons.LIBRARY_MUSIC, label="Music"),
                ft.NavigationRailDestination(icon=ft.Icons.SYSTEM_UPDATE_OUTLINED, selected_icon=ft.Icons.SYSTEM_UPDATE, label="Update"),
                ft.NavigationRailDestination(icon=ft.Icons.TERMINAL_OUTLINED, selected_icon=ft.Icons.TERMINAL, label="Logs"),
            ])
        page.title = "Bernard"
        page.theme = ft.Theme(color_scheme_seed=SEED_COLOR)
        page.dark_theme = ft.Theme(color_scheme_seed=SEED_COLOR)
        page.theme_mode = ft.ThemeMode.SYSTEM
        page.padding = 0
        page.add(ft.Column([
            ft.Row([rail, ft.VerticalDivider(width=1), self.body], expand=True),
            ft.Container(self.status, padding=ft.Padding.symmetric(horizontal=16, vertical=4)),
        ], expand=True, spacing=0))

    @staticmethod
    def placeholder(title, text):
        return ft.Column([ft.Text(title, theme_style=ft.TextThemeStyle.HEADLINE_SMALL), ft.Text(text)])

    def go(self, e):
        self.body.content = self.pages[e.control.selected_index]
        self.page.update()

    def status_text(self):
        return f"Port {self.port}" + (f"  ·  {self.busy}…" if self.busy else "")

    # one command at a time on the port (UI contract)
    def acquire(self, title):
        if self.busy:
            self.notify(f"Wait: {self.busy}")
            return False
        self.busy = title
        self.status.value = self.status_text()
        self.page.update()
        return True

    def release(self):
        self.busy = None
        self.status.value = self.status_text()
        self.page.update()

    def notify(self, text):
        self.page.show_dialog(ft.SnackBar(ft.Text(text)))

    def show_error(self, title, event, details):
        text = (event or {}).get("text", "Something went wrong.")
        hint = (event or {}).get("hint")
        details_text = ft.Text(details or "(no details)", selectable=True, size=12, visible=False, font_family="monospace")
        dialog = ft.AlertDialog(
            title=title,
            content=ft.Column([ft.Text(text), *([ft.Text(hint)] if hint else []), details_text],
                              tight=True, scroll=ft.ScrollMode.AUTO),
            actions=[
                ft.TextButton("Show details", on_click=lambda e: (setattr(details_text, "visible", True), self.page.update())),
                ft.TextButton("Close", on_click=lambda e: self.page.pop_dialog()),
            ])
        self.page.show_dialog(dialog)


def run(port):
    ft.run(lambda page: App(page, port))
