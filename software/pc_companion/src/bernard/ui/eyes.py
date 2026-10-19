"""Bernard's eyes in the app: the robot's own 16x8 LED animations (eyes.json,
from software/tools/matrix-eyes-mcp), drawn LED by LED.

They are the app's status light, never its only sign (the text next to them
says the same):
  moods, looping until changed:  idle, happy, busy, sad, asleep
  reactions, played once:        heart, smile, next, prev, annoyed
"""
import asyncio
import json
from pathlib import Path

import flet as ft

from bernard.ui import theme

_ANIMS = json.loads((Path(__file__).with_name("eyes.json")).read_text())["anims"]
_CLOSED = {"rows": ["." * 16] * 5 + [".######..######."] + ["." * 16] * 2, "ms": 4000}
_PEEK = {"rows": ["." * 16] * 4 + [".######..######."] + [".#....#..#....#."] + [".######..######."] + ["." * 16],
         "ms": 180}

MOODS = {
    "idle": _ANIMS["mood_idle"],
    "happy": _ANIMS["mood_happy"],
    "busy": _ANIMS["react_look_left"] + _ANIMS["react_look_right"],  # thinking hard
    "sad": _ANIMS["mood_sad"],
    "asleep": [_CLOSED, _PEEK, _CLOSED],
}
REACTIONS = {
    "heart": _ANIMS["react_heart"],
    "smile": _ANIMS["react_smile"],
    "next": _ANIMS["react_Next"],
    "prev": _ANIMS["react_Prev"],
    "annoyed": _ANIMS["react_annoyed"],
}


NOTE = [  # a beamed note in LEDs: the cover when the player has none
    "............",
    "....########",
    "....########",
    "....#......#",
    "....#......#",
    "....#......#",
    "....#......#",
    "..###....###",
    ".####...####",
    ".####...####",
    "..##.....##.",
    "............",
]


def dot_art(rows, dot=10, gap=4, on=ft.Colors.ON_SURFACE_VARIANT, off=None):
    """A still picture in the eyes' LED dots (`#` lit), in theme colors."""
    off = off or ft.Colors.with_opacity(0.12, ft.Colors.ON_SURFACE_VARIANT)
    return ft.Column([ft.Row([ft.Container(width=dot, height=dot, border_radius=dot / 2,
                                           bgcolor=on if char == "#" else off) for char in line],
                             spacing=gap, tight=True) for line in rows], spacing=gap, tight=True)


class Eyes(ft.Container):
    def __init__(self, dot=8, gap=3, mood="idle", animate=True):
        self._dots = [[ft.Container(width=dot, height=dot, border_radius=dot / 2, bgcolor=theme.LED_OFF)
                       for _ in range(16)] for _ in range(8)]
        self._lit = [[False] * 16 for _ in range(8)]
        rows = [ft.Row(row[:8] + [ft.Container(width=dot * 1.5)] + row[8:], spacing=gap, tight=True)
                for row in self._dots]
        super().__init__(
            ft.Column(rows, spacing=gap, tight=True),
            bgcolor=theme.FACE, border_radius=theme.R_FACE,
            border=ft.Border.all(1, ft.Colors.with_opacity(0.10, ft.Colors.ON_SURFACE)),  # its edge, on a dark page
            padding=ft.Padding.symmetric(horizontal=dot * 2.2, vertical=dot * 1.8),
            alignment=ft.Alignment.CENTER)
        self.mood = mood
        self.animate_frames = animate
        self._reaction = None
        self._wake = asyncio.Event()
        self._running = False
        self._draw(MOODS[mood][0]["rows"])

    # ---- what the app calls

    def set_mood(self, mood):
        if mood != self.mood and mood in MOODS:
            self.mood = mood
            self._wake.set()

    def react(self, reaction):
        if reaction in REACTIONS:
            self._reaction = reaction
            self._wake.set()

    # ---- the animation

    def did_mount(self):
        self._running = True
        self.page.run_task(self._loop)

    def will_unmount(self):
        self._running = False
        self._wake.set()

    async def _loop(self):
        while self._running:
            frames = REACTIONS[self._reaction] if self._reaction else MOODS[self.mood]
            once = self._reaction is not None
            self._reaction = None
            self._wake.clear()
            if not self.animate_frames:  # reduced motion: the mood's first frame, still
                self._show(frames[0])
                await self._wake.wait()
                continue
            for frame in frames:
                self._show(frame)
                try:
                    await asyncio.wait_for(self._wake.wait(), frame["ms"] / 1000)
                    break  # a new mood or reaction: at once
                except asyncio.TimeoutError:
                    pass
            if once:
                continue  # back to the mood

    def _show(self, frame):
        if self._draw(frame["rows"]) and self._running:
            try:
                self.update()
            except Exception:  # the window closed between two frames
                self._running = False

    def _draw(self, rows):
        changed = False
        for y, line in enumerate(rows):
            for x, char in enumerate(line):
                lit = char == "#"
                if lit != self._lit[y][x]:
                    self._lit[y][x] = lit
                    self._dots[y][x].bgcolor = theme.LED_ON if lit else theme.LED_OFF
                    changed = True
        return changed
