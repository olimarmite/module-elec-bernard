"""`bernard --json main monitor`: the log and card events, no board needed."""
import json
import subprocess
import sys

from bernard.boards.main import card_event, classify_line


def test_classify_line():
    assert classify_line("BONUS:amp started") == ("bonus", "info", "amp started")
    assert classify_line("DEBUG:i2c ok") == ("main", "debug", "i2c ok")
    assert classify_line("ERROR:sd fail") == ("main", "error", "sd fail")
    assert classify_line("Started !") == ("main", "info", "Started !")


def test_card_event():
    assert card_event("bonus: SD card inserted") is True
    assert card_event("bonus: SD card removed") is False
    assert card_event("TAP") is None


def test_monitor_bad_port_is_json_events():
    """The UI contract: an error event, then done, and only JSON on stdout."""
    run = subprocess.run(
        [sys.executable, "-m", "bernard", "--json", "main", "-p", "/dev/bernard-absent", "monitor"],
        capture_output=True, text=True, timeout=20)
    events = [json.loads(line) for line in run.stdout.splitlines()]
    assert run.returncode == 1
    assert events[0]["event"] == "error"
    assert "/dev/bernard-absent" in events[0]["text"]
    assert events[-1] == {"event": "done", "ok": False}


def test_mpris_bad_port_is_json_events():
    """`bernard --json main mpris`: the same contract, no D-Bus touched."""
    run = subprocess.run(
        [sys.executable, "-m", "bernard", "--json", "main", "-p", "/dev/bernard-absent", "mpris"],
        capture_output=True, text=True, timeout=20)
    events = [json.loads(line) for line in run.stdout.splitlines()]
    assert run.returncode == 1
    assert events[0]["event"] == "error"
    assert events[-1] == {"event": "done", "ok": False}


def test_robot_local_state_frame_keeps_the_link_in_step():
    """The 'l' frame (the robot plays its SD card) is binary: an ACK (0x06) or an STX
    (0x02) inside its payload must not be taken for one, and the text after it must
    still read as lines. Through a pseudo terminal: the real reader thread."""
    import os
    import struct
    import time

    from bernard.boards import main as board

    master, slave = os.openpty()
    lines = []
    device = board.Device(os.ttyname(slave), 250000, 0.02)
    try:
        device.on_line = lambda text: lines.append(text) or True
        payload = struct.pack(board.MEDIA_UPDATE_FORMAT, b"Clair de lune", b"Debussy", 1, 0x0206, 302)
        assert b"\x06\x02" in payload  # an ACK then an STX, inside the frame
        os.write(master, bytes([board.STX, ord("l")]) + payload + bytes([board.ETX]) + b"BONUS:amp started\n")
        for _ in range(100):
            if device.robot_seq and lines:
                break
            time.sleep(0.02)
        assert device.robot_state == {"status": "playing", "title": "Clair de lune", "artist": "Debussy",
                                      "position": 0x0206, "duration": 302}
        assert device._acks == 0, "a byte of the payload was taken for an ACK"
        assert lines == ["BONUS:amp started"]
        device.robot_time -= board.ROBOT_STALE + 1  # no frame for a while: another source is shown
        assert device.robot_stale_check()["status"] == "none"
    finally:
        device.close()
        os.close(master)
        os.close(slave)


def test_robot_controls_reach_the_board():
    """sd playpause | next | prev: one byte each, 'P' 'N' 'B' (server_command_type_t)."""
    import os
    import time

    from bernard.boards import main as board

    master, slave = os.openpty()
    device = board.Device(os.ttyname(slave), 250000, 0.0)
    try:
        device.ack_mode = False  # no board to ACK here
        for action in ("playpause", "next", "prev"):
            device.robot_control(action)
        time.sleep(0.05)
        assert os.read(master, 16) == b"PNB"
    finally:
        device.close()
        os.close(master)
        os.close(slave)
