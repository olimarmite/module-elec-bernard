"""`bernard --json sd`: the devices, inspect and burn events, no card needed."""
import json
import subprocess
import sys
import tempfile


def run_sd(*args, stdin=None):
    return subprocess.run([sys.executable, "-m", "bernard", "--json", "sd", *args],
                          capture_output=True, text=True, timeout=30, input=stdin)


def test_devices_ends_with_done():
    run = run_sd("devices")
    events = [json.loads(line) for line in run.stdout.splitlines()]
    assert run.returncode == 0
    assert events[-1] == {"event": "done", "ok": True}
    for event in events[:-1]:
        assert event["event"] == "state" and event["name"] == "disk"
        assert event["path"].startswith("/dev/") and event["size"] > 0


def test_burn_refuses_an_unknown_disk():
    run = run_sd("burn", "--device", "/dev/bernard-absent", "--plan", "-", stdin="[]")
    events = [json.loads(line) for line in run.stdout.splitlines()]
    assert run.returncode == 1
    assert events[0]["event"] == "error"
    assert "bernard-absent" in events[0]["text"]
    assert events[-1] == {"event": "done", "ok": False}


def test_inspect_empty_file_is_no_directory():
    """Any file that is not a bonus card: no directory, no tracks, done."""
    with tempfile.NamedTemporaryFile(suffix=".bin") as empty:
        run = run_sd("inspect", empty.name)
    events = [json.loads(line) for line in run.stdout.splitlines()]
    assert run.returncode == 0
    assert events[0]["event"] == "state" and events[0]["name"] == "card"
    assert events[0]["directory"] is False
    assert events[-1] == {"event": "done", "ok": True}


def test_session_serves_requests_on_stdin():
    """The UI's card session: one process, one done per request, no sudo for devices."""
    run = subprocess.run(
        [sys.executable, "-m", "bernard", "--json", "sd", "session"],
        input='{"cmd": "devices"}\n{"cmd": "quit"}\n', capture_output=True, text=True, timeout=30)
    events = [json.loads(line) for line in run.stdout.splitlines()]
    assert run.returncode == 0
    for event in events[:-2]:
        assert event["event"] == "state" and event["name"] == "disk"
    assert events[-2] == {"event": "done", "ok": True}   # the devices request
    assert events[-1] == {"event": "done", "ok": True}   # the quit


def test_file_names_lose_track_numbers_and_noise():
    from bernard.features.sdcard import meta_from_filename
    meta = meta_from_filename("/m/03_nick drake - pink moon (official video).mp3")
    assert (meta["artist"], meta["title"]) == ("nick drake", "pink moon")
    assert meta_from_filename("/m/50 Cent - In da Club.mp3")["artist"] == "50 Cent"  # not a track number
    assert meta_from_filename("/m/07. Air - La femme d'argent.flac")["artist"] == "Air"


def test_enrich_keeps_complete_tags_and_looks_up_the_rest(monkeypatch):
    """No network here: the services are stubbed, the decisions are tested."""
    from bernard.features import sdcard
    asked = []
    monkeypatch.setattr(sdcard, "recognize", lambda path, duration, meta: (asked.append("recognize"), (None, "not recognized"))[1])
    monkeypatch.setattr(sdcard, "musicbrainz_lookup", lambda meta, duration: (asked.append("mb"), None)[1])
    tagged = {"title": "Pink Moon", "artist": "Nick Drake", "album": "Pink Moon", "source": "tags"}
    assert sdcard.enrich("/m/a.mp3", tagged, 124) == (sdcard.clean_meta(tagged), "kept the tags")
    assert asked == []  # complete tags: nothing asked online
    from_name = {"title": "pink moon", "artist": "nick drake", "album": "", "source": "file name"}
    meta, message = sdcard.enrich("/m/a.mp3", from_name, 124)
    assert asked == ["recognize", "mb"] and meta["title"] == "pink moon" and "not recognized" in message
    asked.clear()
    meta, _ = sdcard.enrich(None, {"title": "track01", "artist": "", "album": "", "source": "card"}, 61, "recognize")
    assert asked == ["mb"]  # a song already on the card: no audio, MusicBrainz only

    def broken(*args):
        raise OSError("network down")
    monkeypatch.setattr(sdcard, "recognize", broken)
    monkeypatch.setattr(sdcard, "musicbrainz_lookup", broken)
    meta, message = sdcard.enrich("/m/a.mp3", from_name, 124)
    assert meta["title"] == "pink moon" and "network down" in message  # never raises: the names stay


def test_plan_names_are_cleaned_for_the_card():
    from bernard.features.sdcard import plan_meta
    assert plan_meta({"kind": "file", "path": "x"}) is None
    meta = plan_meta({"kind": "card", "lba": 64, "meta": {"title": "Hoppípolla", "artist": "Sigur Rós",
                                                           "album": "Takk... " * 10}})
    assert (meta["title"], meta["artist"], meta["source"]) == ("Hoppipolla", "Sigur Ros", "edited")
    assert len(meta["album"]) <= 31


def test_tags_json_for_a_song_on_the_card():
    run = run_sd("tags", "--title", "Pink Moon", "--artist", "Nick Drake")
    events = [json.loads(line) for line in run.stdout.splitlines()]
    assert events[0]["name"] == "tags" and events[0]["path"] is None
    assert (events[0]["title"], events[0]["source"]) == ("Pink Moon", "card")
    assert events[-1] == {"event": "done", "ok": True}
