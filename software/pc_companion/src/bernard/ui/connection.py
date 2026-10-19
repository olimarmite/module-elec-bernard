"""The connection to Bernard: one button connects, and it does everything.

One `bernard --json main mpris` command (the runner) for the whole app: the
PC's music mirrored on the robot (the Player page), the robot's buttons on the
PC's player, the robot's own music when it plays its SD card ("robot" states,
the Player page), and every line both boards say (the Logs page). An update
pauses it and connects again after.
"""
import asyncio

from bernard.ui.runner import Run

OFF, CONNECTING, ON = "off", "connecting", "on"


class Connection:
    def __init__(self, app):
        self.app = app
        self.state = OFF
        self.run = None
        self.heard = False  # the robot answered (any state event)
        self.paused = False  # stopped by an update, to connect again after
        self._quit_sent = False
        self._ended = asyncio.Event()
        self._ended.set()

    # ---- what the pages call

    async def connect(self):
        if self.run:
            return
        taken, _ = await self.app.take_port("Connected to Bernard", stop=self.pause, holder=self)
        if not taken:
            return
        self.run = Run(["main", "--port", self.app.port, "mpris",
                        *(["--one-at-a-time"] if self.app.one_at_a_time else [])])
        self._ended.clear()
        self._quit_sent = self.heard = self.paused = False
        self._set(CONNECTING)
        error = None
        run = self.run
        try:
            async for event in run.events():
                kind = event.get("event")
                if kind == "state":
                    if not self.heard:
                        self.heard = True
                        self._set(ON)
                    self.app.on_robot_state(event)
                elif kind == "log":
                    self.app.hear(event)
                elif kind == "error":
                    error = event
        finally:
            self.run = None
            self._ended.set()
            if not self.app.gone():  # the window may have closed under us
                self.app.release()
        if self.app.gone():
            return
        self._set(OFF)
        if not run.ok and not self.paused:
            title = "Bernard stopped answering" if self.heard else "Bernard did not answer"
            self.app.show_error(title, error, run.stderr)

    async def disconnect(self):
        """Ask the command to stop; a second call forces it."""
        if not self.run:
            return
        if not self._quit_sent:
            self._quit_sent = True
            await self.run.send("quit")
        else:
            self.run.cancel()

    async def pause(self):
        """Another task needs the port (an update): stop, and return once stopped."""
        if not self.run:
            return
        self.paused = True
        await self.disconnect()
        try:
            await asyncio.wait_for(self._ended.wait(), 5)
        except asyncio.TimeoutError:
            if self.run:
                self.run.cancel()
            await self._ended.wait()

    async def send(self, command):
        """playpause | next | prev | vol N: the same as the robot's buttons;
        sd playpause|next|prev: the robot's SD card; one-at-a-time on|off: the setting."""
        if self.run and self.state == ON:
            await self.run.send(command)

    # ---- state

    def _set(self, state):
        self.state = state
        self.app.connection_changed(state)
