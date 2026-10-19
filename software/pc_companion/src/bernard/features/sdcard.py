"""Prepare a raw SD card for the bonus_pcb board (no filesystem).

Interactive (curses TUI):
  bernard sd ~/Music          # choose the card, keep / add / order tracks, tag, convert, burn

The tracks already on the card are kept: the directory points to each track's sectors, so
reordering, removing or re-tagging only rewrites the directory, and new tracks are written
after the existing data (the directory last: an interrupted burn leaves the old directory
valid). Removed tracks leave a hole; "compact" rewrites everything contiguously.

Metadata (artist / title / album), always plain ASCII (transliterated: "Bjork", "Motorhead"):
  1. the file's tags, 2. else "Artist - Title" from the file name,
  3. on request in the playlist screen: l = MusicBrainz text search (no key),
     f = audio recognition: AcoustID when set up (Chromaprint fingerprint computed by ffmpeg itself,
     or fpcalc if ffmpeg lacks it, + a free key:
     https://acoustid.org/new-application, ACOUSTID_KEY=... or ~/.config/bonus_sdcard/acoustid_key),
     then Shazam (no key; unofficial client "shazamio", up to 3 passages sent, 2 must agree);
     MusicBrainz fills the album when missing. e = edit by hand.

Non interactive:
  bernard sd build --out card.img a.mp3 b.flac   # image file only, touches no disk
  bernard sd inspect card.img                     # print the directory of an image
  bernard sd inspect /dev/sda                     # same, from the card (sudo)
  bernard sd devices                              # removable disks the burn would accept
  bernard sd tags a.mp3 [--musicbrainz] [--shazam] [--acoustid]   # show the metadata found

Card layout (all little endian, 512-byte sectors):
  LBA 0            header: magic "BRNRDSD1", version u16 (2), track count u16, sample rate u32,
                   directory sectors u16, reserved u16, total sectors u32, CRC-32 of the entries u32
  LBA 1..63        entries, 128 bytes each (252 max): start LBA u32, WAV size u32,
                   PCM data offset u32, PCM data size u32, duration ms u32,
                   title (40 bytes), artist (36), album (32), ASCII NUL padded
                   (version 1: 64-byte entries, a 44-byte name: still read)
  LBA 64..         the WAV files back to back, each starting on a sector: RIFF/WAVE,
                   PCM 16-bit mono 41667 Hz (the board's I2S rate), 44-byte header, then a
                   LIST/INFO chunk (INAM, IART, IPRD) after the samples: readable as-is on a PC.

Burning overwrites the whole start of the card (partition table, FAT): the card is no longer
readable as a normal SD card until reformatted.
"""
import argparse
import curses
import difflib
import json
import os
import re
import struct
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zlib

try:
    from unidecode import unidecode
except ImportError:  # run with plain python3: accents dropped, other scripts lost
    unidecode = None

from bernard.events import Emitter

RATE = 41667
SECTOR = 512
DIR_SECTORS = 64
MAGIC = b"BRNRDSD1"
VERSION = 2
ENTRY_SIZES = {1: 64, 2: 128}
ENTRY_SIZE = ENTRY_SIZES[VERSION]
MAX_TRACKS = (DIR_SECTORS - 1) * SECTOR // ENTRY_SIZE
FIELDS = (("title", 40), ("artist", 36), ("album", 32))  # bytes incl. the final NUL
AUDIO_EXT = {".mp3", ".flac", ".wav", ".ogg", ".opus", ".m4a", ".aac", ".wma", ".aif", ".aiff", ".webm", ".mka"}
MAX_CARD_BYTES = 256 * 10**9
LOUDNORM = "loudnorm=I=-16:TP=-1.5:LRA=11"  # same level for every track, peaks under -1.5 dBTP
USER_AGENT = "bonus_pcb-sdcard/2.0 (DIY audio board card tool)"


# ---------------------------------------------------------------- text / metadata

def to_ascii(text, limit=None):
    """Plain printable ASCII, no accents: transliterated, then anything else dropped."""
    text = text or ""
    if unidecode:
        text = unidecode(text)
    else:
        text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^\x20-\x7E]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        text = re.sub(r"[\s,&/;+-]+$", "", text[:limit])  # no dangling " &" after the cut
    return text


def clean_meta(meta):
    """ASCII fields for the card; q_title / q_artist keep the original text for online searches."""
    out = {name: to_ascii(meta.get(name, ""), size - 1) for name, size in FIELDS}
    out["source"] = meta.get("source", "")
    for name in ("title", "artist"):
        out["q_" + name] = meta.get("q_" + name) or meta.get(name, "")
    return out


# noise found in downloaded file names
_NOISE = re.compile(r"[\(\[][^\)\]]*(official|video|audio|lyrics?|clip|hd|hq|4k|remaster(ed)?|visuali[sz]er|"
                    r"music video|full album)[^\)\]]*[\)\]]", re.I)


def meta_from_filename(path):
    base = os.path.splitext(os.path.basename(path))[0]
    # the track number first, while "_" still tells it apart: "01 - ", "07. ", "03_" (not "50 Cent")
    base = re.sub(r"^\d{1,3}\s*[-._]\s*", "", base)
    base = _NOISE.sub(" ", base.replace("_", " "))
    base = re.sub(r"\s+-\s+music video from .*$", "", base, flags=re.I).strip()
    parts = [p.strip() for p in re.split(r"\s+[-–—]\s+", base) if p.strip()]
    if len(parts) >= 2:
        return {"artist": parts[0], "title": " - ".join(parts[1:]), "album": "", "source": "file name"}
    return {"artist": "", "title": base or "track", "album": "", "source": "file name"}


def probe(path):
    """(duration s or None, tags dict) in one ffprobe call."""
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:format_tags:stream_tags",
                              "-of", "json", path], capture_output=True, text=True, timeout=20).stdout
        info = json.loads(out)
    except (subprocess.SubprocessError, json.JSONDecodeError):
        return None, {}
    tags = {}
    for s in info.get("streams", []) + [info.get("format", {})]:
        for k, v in (s.get("tags") or {}).items():
            tags[k.lower()] = v
    try:
        duration = float(info["format"]["duration"])
    except (KeyError, ValueError):
        duration = None
    return duration, tags


def initial_meta(path, tags):
    guess = meta_from_filename(path)
    if tags.get("title"):
        meta = {"title": tags["title"], "artist": tags.get("artist") or tags.get("album_artist") or guess["artist"],
                "album": tags.get("album", ""), "source": "tags"}
    else:
        meta = guess
    return clean_meta(meta)


def join_artists(credits):
    """MusicBrainz / AcoustID artist credit -> "A, B & C" (no dangling joiner)."""
    text = "".join(a.get("name", "") + a.get("joinphrase", "") for a in credits)
    return re.sub(r"[\s,&/;+-]+$", "", text)


def http_json(url, timeout=10, tries=4):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code not in (429, 502, 503) or attempt == tries - 1:
                raise
            time.sleep(1.5 * (attempt + 1))  # rate limited / busy: back off and retry


_last_mb = [0.0]


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", to_ascii(text).lower()).strip()


def similar(a, b):
    return difflib.SequenceMatcher(None, _norm(a), _norm(b)).ratio()


def same_title(a, b):
    """Close enough, or one contains the other ("Game OST - The Rebel Path (Cello)" vs "The Rebel Path")."""
    na, nb = _norm(a), _norm(b)
    short, long_ = sorted((na, nb), key=len)
    return similar(a, b) >= 0.6 or (len(short) >= 4 and short in long_)


def musicbrainz_lookup(meta, duration=None):
    """Text search on MusicBrainz (no key, 1 request/s). Returns a new meta or None."""
    if not meta.get("title"):
        return None
    wait = 1.1 - (time.time() - _last_mb[0])
    if wait > 0:
        time.sleep(wait)
    _last_mb[0] = time.time()
    title = (meta.get("q_title") or meta["title"]).replace('"', "")
    want_artist = (meta.get("q_artist") or meta.get("artist") or "").replace('"', "")
    q = f'recording:"{title}"'
    if want_artist:
        q += f' AND artist:"{want_artist}"'
    data = http_json("https://musicbrainz.org/ws/2/recording?" +
                     urllib.parse.urlencode({"query": q, "fmt": "json", "limit": 10}))
    best = None
    for rec in data.get("recordings", []):
        score = int(rec.get("score", 0))
        if score < 85:
            continue
        length = (rec.get("length") or 0) / 1000
        if duration and length and abs(length - duration) > max(10, duration * 0.1):
            continue  # same title, other version (live, edit...)
        artist = join_artists(rec.get("artist-credit", []))
        if similar(rec.get("title", ""), title) < 0.85:
            continue  # "Curse" must not become "Curse Curse Curse!"
        if want_artist:
            if similar(artist, want_artist) < 0.7:
                continue
        elif not (duration and length and abs(length - duration) <= 3):
            continue  # title alone is too vague: the length must match too
        releases = sorted(rec.get("releases") or [], key=release_rank)
        album = releases[0]["title"] if releases else ""
        quality = release_rank(releases[0])[:3] if releases else (9, 9, 9)
        cand = ((-score, quality), {"title": rec.get("title", ""), "artist": artist, "album": album,
                                    "source": f"MusicBrainz {score}%"})
        if best is None or cand[0] < best[0]:
            best = cand
    if not best:
        return None
    found = best[1]
    if meta.get("source") in ("tags", "edited", "card"):  # keep what the user's tags already say
        found = {k: meta.get(k) or v for k, v in found.items()} | {"source": found["source"] + " + tags"}
    return clean_meta(found)


def release_rank(release):
    """Sort key, best first: official studio album, then single/EP, oldest; bootlegs and lives last."""
    group = release.get("release-group") or {}
    kind = {"Album": 0, "EP": 1, "Single": 2}.get(group.get("primary-type"), 3)
    return (0 if release.get("status", "Official") == "Official" else 1,
            1 if group.get("secondary-types") else 0,  # live, compilation, soundtrack, remix...
            kind,
            release.get("date") or "9999")


def acoustid_key():
    key = os.environ.get("ACOUSTID_KEY", "").strip()
    path = os.path.expanduser("~/.config/bonus_sdcard/acoustid_key")
    if not key and os.path.exists(path):
        key = open(path).read().strip()
    return key


def fpcalc_path():
    import glob
    found = shutil.which("fpcalc") or sorted(glob.glob("/nix/store/*-chromaprint-*/bin/fpcalc"))
    return found if isinstance(found, str) else (found[-1] if found else None)


def chromaprint(path):
    """(duration s, fingerprint) for AcoustID: ffmpeg's own chromaprint muxer (no extra install
    when ffmpeg is built with --enable-chromaprint, as Fedora's is), else the fpcalc tool."""
    out = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vn", "-t", "120", "-ac", "1",
                          "-f", "chromaprint", "-fp_format", "base64", "-"], capture_output=True, timeout=120)
    fp = out.stdout.decode(errors="replace").strip()
    if out.returncode == 0 and fp:
        return probe(path)[0] or 0, fp
    fpcalc = fpcalc_path()
    if not fpcalc:
        raise RuntimeError("ffmpeg has no chromaprint muxer and fpcalc is missing (sudo dnf install chromaprint-tools)")
    res = subprocess.run([fpcalc, "-json", path], capture_output=True, text=True, timeout=120)
    if res.returncode != 0:
        raise RuntimeError(f"fpcalc failed: {res.stderr.strip()[:80]}")
    data = json.loads(res.stdout)
    return data["duration"], data["fingerprint"]


def acoustid_lookup(path):
    """Audio fingerprint -> AcoustID -> MusicBrainz metadata. Returns (meta or None, message)."""
    key = acoustid_key()
    if not key:
        return None, "no AcoustID key: https://acoustid.org/new-application, then ACOUSTID_KEY=..."
    try:
        duration, fingerprint = chromaprint(path)
    except (RuntimeError, subprocess.SubprocessError) as e:
        return None, str(e)
    data = http_json("https://api.acoustid.org/v2/lookup?" + urllib.parse.urlencode(
        {"client": key, "meta": "recordings releasegroups compress", "duration": int(duration),
         "fingerprint": fingerprint}), timeout=20)
    if data.get("status") != "ok":
        return None, f"AcoustID: {data.get('error', {}).get('message', 'error')}"
    for res in sorted(data.get("results", []), key=lambda r: -r.get("score", 0)):
        for rec in res.get("recordings") or []:
            if not rec.get("title"):
                continue
            groups = rec.get("releasegroups") or []
            album = next((g["title"] for g in groups if g.get("type") == "Album" and not g.get("secondarytypes")),
                         groups[0]["title"] if groups else "")
            artist = join_artists(rec.get("artists", []))
            score = int(res.get("score", 0) * 100)
            if score < 50:
                return None, f"no confident match (best {score}%)"
            return clean_meta({"title": rec["title"], "artist": artist, "album": album,
                               "source": f"AcoustID {score}%"}), "ok"
    return None, "not recognized"


_last_shazam = [0.0]


def _shazam_track(out):
    track = out.get("track") or {}
    if not track.get("title"):
        return None
    info = {m.get("title"): m.get("text") for sec in track.get("sections", []) for m in (sec.get("metadata") or [])}
    return {"title": track["title"], "artist": track.get("subtitle", ""), "album": info.get("Album", "")}


def shazam_lookup(path, duration=None, current=None):
    """Shazam recognition. Shazam can be confidently wrong, so: whole file, then excerpts at 60 % and
    30 %, until two agree (confirmed) or the passages run out (single answer: flagged). A result that
    contradicts existing tags never replaces them. Returns (meta or None, message)."""
    import asyncio
    import warnings
    warnings.filterwarnings("ignore", category=SyntaxWarning)  # pydub's old regexes
    try:
        from shazamio import Shazam
    except ImportError as e:
        return None, f"shazamio missing ({e}): install the app with uv (uv run bernard sd)"
    duration = duration or probe(path)[0] or 0
    shazam = Shazam()
    found = []
    with tempfile.TemporaryDirectory(prefix="bonus_shazam_") as tmp:
        for offset in [None] + ([duration * 0.6, duration * 0.3] if duration > 40 else []):
            source = path
            if offset is not None:
                source = os.path.join(tmp, "clip.wav")
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{offset:.1f}", "-t", "15", "-i", path,
                                "-vn", "-ac", "1", "-ar", "16000", source], check=True, timeout=60)
            wait = 1.5 - (time.time() - _last_shazam[0])  # stay polite: Shazam blocks bursts
            if wait > 0:
                time.sleep(wait)
            _last_shazam[0] = time.time()
            hit = _shazam_track(asyncio.run(shazam.recognize(source)))
            if not hit:
                continue
            same = [f for f in found if similar(f["title"], hit["title"]) >= 0.8]
            found.append(hit)
            if same:
                best, confirmed = same[0] if same[0]["album"] else hit, True
                break
        else:
            if not found:
                return None, "not recognized by Shazam"
            best, confirmed = found[0], False
    meta = dict(best, source="Shazam" if confirmed else "Shazam? (1 passage only, check)")
    label = f"{meta['artist']} - {meta['title']}"
    if current and current.get("source") in ("tags", "edited", "card") and current.get("title") \
            and not same_title(current["title"], meta["title"]):
        return None, f"Shazam says '{to_ascii(label)}', the tags say otherwise: kept the tags (e to edit)"
    if not meta["album"]:
        try:
            mb = musicbrainz_lookup(clean_meta(meta), duration)
            if mb and mb["album"]:
                meta["album"], meta["source"] = mb["album"], meta["source"] + " + MusicBrainz"
        except (OSError, ValueError):
            pass
    return clean_meta(meta), "ok"


def recognize(path, duration=None, current=None):
    """Audio recognition: AcoustID first when set up (exact fingerprint, scored), then Shazam
    (no key, larger catalogue, sometimes confidently wrong: see shazam_lookup)."""
    msg = ""
    if acoustid_key():
        meta, msg = acoustid_lookup(path)
        if meta:
            return meta, msg
    meta, msg2 = shazam_lookup(path, duration, current)
    return meta, (f"AcoustID: {msg}; {msg2}" if msg and not meta else msg2)


def enrich(path=None, meta=None, duration=None, mode="auto"):
    """The best names for a song, without asking: what the TUI's l / f give, chained.

      auto       complete tags (title and artist) are kept, MusicBrainz only fills a missing
                 album; anything else (a file name, a missing artist): audio recognition
                 (AcoustID when set up, then Shazam), then a MusicBrainz text search
      recognize  audio recognition, then MusicBrainz (the UI's "look it up again")
      text       MusicBrainz text search only

    path None: a song already on the card, no audio to recognize (text only). Every service
    error is a message, never an exception: the song keeps what it had.
    Returns (meta, message); meta is clean_meta (ASCII, the card's field sizes)."""
    if meta is None:
        duration, tags = probe(path)
        meta = initial_meta(path, tags)
    meta = clean_meta(meta)
    complete = meta.get("source") in ("tags", "edited", "card") and meta.get("title") and meta.get("artist")
    if mode == "auto" and complete:
        if meta.get("album"):
            return meta, "kept the tags"
        mode = "text"  # only the album is missing
    messages = []
    if mode in ("auto", "recognize") and path:
        try:
            found, message = recognize(path, duration, meta)
        except Exception as error:  # network, the unofficial Shazam client changing...
            found, message = None, f"recognition failed: {error}"
        if found:
            return found, message
        messages.append(message)
    try:
        found = musicbrainz_lookup(meta, duration)
    except Exception as error:
        found, messages = None, messages + [f"MusicBrainz failed: {error}"]
    if found:
        return found, "ok"
    return meta, "; ".join(messages) or "no match on MusicBrainz"


def meta_line(meta):
    text = f"{meta['artist']} - {meta['title']}" if meta.get("artist") else meta.get("title", "")
    return text + (f"  [{meta['album']}]" if meta.get("album") else "")


# ---------------------------------------------------------------- audio

def scan_folder(folder):
    files = []
    for name in sorted(os.listdir(folder), key=str.lower):
        path = os.path.join(folder, name)
        if os.path.isfile(path) and os.path.splitext(name)[1].lower() in AUDIO_EXT:
            files.append(path)
    return files


def convert(src, dst, normalize=True, progress=None, duration=None):
    """src -> WAV PCM s16le mono RATE, no metadata from ffmpeg (clean 44-byte header).
    progress(fraction) is called while ffmpeg runs."""
    duration = duration or probe(src)[0] or 0
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-vn", "-map_metadata", "-1", "-bitexact"]
    if normalize:
        cmd += ["-af", LOUDNORM]
    cmd += ["-ac", "1", "-ar", str(RATE), "-acodec", "pcm_s16le", "-f", "wav", "-progress", "pipe:1", dst]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    for line in proc.stdout:
        if progress and line.startswith("out_time_us=") and duration > 0:
            try:
                progress(min(1.0, int(line.split("=")[1]) / 1e6 / duration))
            except ValueError:
                pass
    err = proc.stderr.read()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed on {src}: {err.strip()}")
    if progress:
        progress(1.0)


def add_info_chunk(wav, meta):
    """Appends LIST/INFO (INAM title, IART artist, IPRD album) after the samples, fixes the RIFF size."""
    sub = b""
    for cid, key in ((b"INAM", "title"), (b"IART", "artist"), (b"IPRD", "album")):
        if meta.get(key):
            text = meta[key].encode("ascii") + b"\0"
            text += b"\0" * (len(text) & 1)
            sub += cid + struct.pack("<I", len(text)) + text
    if not sub:
        return
    with open(wav, "r+b") as f:
        f.seek(0, 2)
        if f.tell() & 1:
            f.write(b"\0")
        f.write(b"LIST" + struct.pack("<I", 4 + len(sub)) + b"INFO" + sub)
        size = f.tell()
        f.seek(4)
        f.write(struct.pack("<I", size - 8))


def parse_wav(path):
    """Checks a WAV is what the board plays. Returns (data_offset, data_size)."""
    with open(path, "rb") as f:
        head = f.read(12)
        if head[:4] != b"RIFF" or head[8:12] != b"WAVE":
            raise ValueError(f"{path}: not a RIFF/WAVE file")
        fmt = None
        while True:
            chunk = f.read(8)
            if len(chunk) < 8:
                raise ValueError(f"{path}: no data chunk")
            cid, size = chunk[:4], struct.unpack("<I", chunk[4:])[0]
            if cid == b"fmt ":
                fmt = struct.unpack("<HHIIHH", f.read(16))
                f.seek(size - 16 + (size & 1), 1)
            elif cid == b"data":
                if fmt is None:
                    raise ValueError(f"{path}: data before fmt")
                tag, channels, rate, _, _, bits = fmt
                if (tag, channels, rate, bits) != (1, 1, RATE, 16):
                    raise ValueError(f"{path}: need PCM mono {RATE} Hz 16-bit, got tag {tag} {channels} ch "
                                     f"{rate} Hz {bits}-bit")
                return f.tell(), size
            else:
                f.seek(size + (size & 1), 1)


# ---------------------------------------------------------------- image / directory

def make_directory(entries, total_sectors):
    """entries: dicts with lba, size, data_offset, data_size, duration_ms, meta.
    Returns the DIR_SECTORS * 512 bytes of header + entries (version 2)."""
    if len(entries) > MAX_TRACKS:
        raise ValueError(f"at most {MAX_TRACKS} tracks")
    blob = bytearray()
    for e in entries:
        blob += struct.pack("<IIIII", e["lba"], e["size"], e["data_offset"], e["data_size"], e["duration_ms"])
        for name, size in FIELDS:
            blob += to_ascii(e["meta"].get(name, ""), size - 1).encode("ascii").ljust(size, b"\0")
    header = MAGIC + struct.pack("<HHIHHII", VERSION, len(entries), RATE, DIR_SECTORS, 0, total_sectors,
                                 zlib.crc32(blob))
    return bytes(header.ljust(SECTOR, b"\0") + blob.ljust((DIR_SECTORS - 1) * SECTOR, b"\0"))


def wav_entry(meta, wav, lba):
    data_offset, data_size = parse_wav(wav)
    return dict(lba=lba, size=os.path.getsize(wav), data_offset=data_offset, data_size=data_size,
                duration_ms=data_size // 2 * 1000 // RATE, meta=meta, wav=wav)


def sectors(nbytes):
    return (nbytes + SECTOR - 1) // SECTOR


def build_image(tracks, out_path):
    """tracks: list of (meta, wav_path). Writes a full card image, returns its size in bytes."""
    if not tracks:
        raise ValueError("no track")
    entries, lba = [], DIR_SECTORS
    for meta, wav in tracks:
        e = wav_entry(meta, wav, lba)
        entries.append(e)
        lba += sectors(e["size"])
    with open(out_path, "wb") as out:
        out.write(make_directory(entries, lba))
        for e in entries:
            out.seek(e["lba"] * SECTOR)
            with open(e["wav"], "rb") as f:
                out.write(f.read())
            out.write(b"\0" * ((-e["size"]) % SECTOR))
    return lba * SECTOR


def _field(raw):
    return raw.split(b"\0")[0].decode("ascii", "replace")


def read_directory(blob):
    """Parses the first DIR_SECTORS sectors (version 1 or 2). Returns (header dict, [entries])."""
    if blob[:8] != MAGIC:
        raise ValueError("no bonus_pcb directory (magic not found): blank or foreign card")
    version, count, rate, dir_sectors, _, total, crc = struct.unpack("<HHIHHII", blob[8:28])
    if version not in ENTRY_SIZES:
        raise ValueError(f"unknown directory version {version}")
    size = ENTRY_SIZES[version]
    entries_blob = blob[SECTOR:SECTOR + count * size]
    if zlib.crc32(entries_blob) != crc:
        raise ValueError("directory CRC mismatch")
    entries = []
    for i in range(count):
        e = entries_blob[i * size:(i + 1) * size]
        lba, wav_size, data_offset, data_size, duration_ms = struct.unpack("<IIIII", e[:20])
        if version == 1:
            meta = {"title": _field(e[20:64]), "artist": "", "album": ""}
        else:
            meta, pos = {}, 20
            for name, flen in FIELDS:
                meta[name] = _field(e[pos:pos + flen])
                pos += flen
        meta["source"] = "card"
        entries.append(dict(lba=lba, size=wav_size, data_offset=data_offset, data_size=data_size,
                            duration_ms=duration_ms, meta=meta))
    return dict(version=version, count=count, rate=rate, dir_sectors=dir_sectors, total_sectors=total), entries


# ---------------------------------------------------------------- raw device access (sudo)

def _askpass_script():
    """A one-line askpass for `sudo -A`: zenity's password dialog (kdialog / yad as fallbacks).
    The UI never sees the password: sudo itself asks for it."""
    handle, path = tempfile.mkstemp(prefix="bernard-askpass-", suffix=".sh")
    with os.fdopen(handle, "w") as script:
        script.write('#!/bin/sh\n'
                      'exec zenity --password --title="Bernard: reading and writing the card '
                      'needs the administrator password" 2>/dev/null\n'
                      '|| exec kdialog --password "Bernard: administrator password" 2>/dev/null\n'
                      '|| exec yad --entry --hide-text --title="Bernard" 2>/dev/null\n')
    os.chmod(path, 0o700)
    return path


def ensure_admin(emit=None):
    """Makes sudo work for the raw card access. Credentials already cached: nothing asked.
    Else one prompt: on the terminal when there is one, a graphical dialog (sudo -A) when
    `bernard sd` was started from the UI. All the later `sudo -n` calls ride the same ticket."""
    if subprocess.run(["sudo", "-n", "true"], capture_output=True).returncode == 0:
        return True
    path = None
    try:
        if sys.stdin.isatty():
            prompt = subprocess.run(["sudo", "-v"], capture_output=True).returncode == 0
        else:
            path = _askpass_script()
            prompt = subprocess.run(["sudo", "-A", "-v"],
                                    env=dict(os.environ, SUDO_ASKPASS=path), capture_output=True).returncode == 0
    finally:
        if path is not None:
            os.unlink(path)
    if prompt:
        return True
    if emit is not None:
        emit.error("the administrator password is needed",
                   "answer the dialog, or run `sudo -v` in a terminal first")
    return False


def dev_read(device, offset, length, interactive=False):
    sudo = ["sudo"] if interactive else ["sudo", "-n"]
    return subprocess.run(sudo + ["dd", f"if={device}", "bs=1M", f"skip={offset}", f"count={length}",
                                  "iflag=skip_bytes,count_bytes", "status=none"],
                          check=True, capture_output=True).stdout


def dev_write(device, offset, path, progress=False):
    subprocess.run(["sudo", "dd", f"if={path}", f"of={device}", "bs=1M", f"seek={offset}",
                    "oflag=seek_bytes", "conv=fsync,notrunc", "status=progress" if progress else "status=none"],
                   check=True)


def read_head(source, interactive=True):
    if source.startswith("/dev/"):
        return dev_read(source, 0, DIR_SECTORS * SECTOR, interactive)
    with open(source, "rb") as f:
        return f.read(DIR_SECTORS * SECTOR)


def card_directory(device):
    """(header, entries) of the card, or (None, []) when it has no bonus_pcb directory."""
    try:
        return read_directory(read_head(device, interactive=False))
    except ValueError:
        return None, []


def print_directory(source):
    head, entries = read_directory(read_head(source))
    print(f"{source}: version {head['version']}, {head['count']} tracks at {head['rate']} Hz, "
          f"{head['total_sectors'] * SECTOR / 1e6:.1f} MB used")
    for i, e in enumerate(entries, 1):
        print(f"  {i:3d}. {e['duration_ms'] // 60000}:{e['duration_ms'] // 1000 % 60:02d}  {meta_line(e['meta'])}"
              f"   (LBA {e['lba']}, {e['size'] / 1e6:.1f} MB)")


# ---------------------------------------------------------------- devices

def removable_disks():
    """Whole removable disks small enough to be a memory card, never the system disk."""
    out = subprocess.run(["lsblk", "-J", "-b", "-o", "NAME,PATH,SIZE,RM,HOTPLUG,TRAN,TYPE,MODEL,MOUNTPOINTS"],
                         capture_output=True, text=True, check=True).stdout
    disks = []
    for d in json.loads(out)["blockdevices"]:
        if d.get("type") != "disk":
            continue
        removable = str(d.get("rm")).lower() in ("1", "true") or str(d.get("hotplug")).lower() in ("1", "true")
        mounts = [m for c in [d] + d.get("children", []) for m in (c.get("mountpoints") or []) if m]
        system = any(m in ("/", "/boot", "/boot/efi", "/home") for m in mounts)
        size = int(d.get("size") or 0)
        if removable and not system and 0 < size <= MAX_CARD_BYTES:
            disks.append(dict(path=d["path"], size=size, model=(d.get("model") or "").strip(),
                              tran=d.get("tran") or "", mounts=mounts,
                              parts=[c["path"] for c in d.get("children", [])]))
    return disks


def describe(disk):
    mounts = ", ".join(disk["mounts"]) or "not mounted"
    return f"{disk['path']}  {disk['size'] / 1e9:.1f} GB  {disk['model'] or '?'} ({disk['tran']})  [{mounts}]"


# ---------------------------------------------------------------- plan

def item_seconds(item, durations):
    return item["entry"]["duration_ms"] / 1000 if item["kind"] == "card" else durations.get(item["path"])


def plan_stats(items, header, entries, durations, compact):
    """What a burn would do: mode, bytes to write, bytes wasted by removed tracks, card end."""
    new_bytes = sum((durations.get(i["path"]) or 0) * RATE * 2 for i in items if i["kind"] == "file")
    kept = [i["entry"] for i in items if i["kind"] == "card"]
    kept_bytes = sum(sectors(e["size"]) * SECTOR for e in kept)
    if header is None or compact:
        write = DIR_SECTORS * SECTOR + kept_bytes + new_bytes
        return dict(mode="full", write=write, end=write, wasted=0)
    used = sum(sectors(e["size"]) * SECTOR for e in entries)
    return dict(mode="incremental", write=DIR_SECTORS * SECTOR + new_bytes,
                end=header["total_sectors"] * SECTOR + new_bytes, wasted=used - kept_bytes)


def confirm_device(disk, what):
    print("\n" + "=" * 70)
    print(f"{what} on {describe(disk)}")
    name = os.path.basename(disk["path"])
    if input(f"Type the device name ({name}) to confirm, anything else cancels: ").strip() != name:
        print("Cancelled, nothing written.")
        return False
    for part in disk["parts"]:
        subprocess.run(["udisksctl", "unmount", "-b", part], capture_output=True)
    return True


def verify(device, offset, path):
    with open(path, "rb") as f:
        want = f.read()
    return dev_read(device, offset, len(want), interactive=True) == want


def burn(disk, items, header, workdir, compact, emit=None, confirm=True):
    """Outside curses. Full rewrite (blank card, or compact) or incremental (new tracks after the
    existing data, then the directory). `emit`: the JSON events of `bernard sd burn`; `confirm=False`
    when the caller already confirmed (the UI, with the disk name and size)."""
    device = disk["path"]
    new = [i for i in items if i["kind"] == "file"]

    def say(progress, text):  # a burn step: a terminal line, or where the UI's bar is
        if emit is None:
            print(text, flush=True)
        else:
            emit.progress(progress, text)

    if header is None or compact:
        if confirm and not confirm_device(disk, "FULL REWRITE: everything on the card is replaced"):
            return False
        tracks = []
        for n, item in enumerate(items):
            if item["kind"] == "card":  # read kept tracks back from the card first
                e = item["entry"]
                path = os.path.join(workdir, f"kept_{n:03d}.wav")
                say(80 + n * 5 // len(items), f"reading back {meta_line(item['meta'])}...")
                with open(path, "wb") as f:
                    f.write(dev_read(device, e["lba"] * SECTOR, e["size"], interactive=True))
                tracks.append((item["meta"], path))
            else:
                tracks.append((item["meta"], item["wav"]))
        image = os.path.join(workdir, "card.img")
        say(85, "building the card image")
        size = build_image(tracks, image)
        say(88, f"writing {size / 1e6:.1f} MB...")
        dev_write(device, 0, image, progress=True)
        say(95, "verifying what was written")
        ok = verify(device, 0, image)
    else:
        if confirm and not confirm_device(disk, f"INCREMENTAL: {len(new)} new tracks written after the existing data, "
                                                f"directory rewritten"):
            return False
        lba = header["total_sectors"]
        entries, regions = [], []
        for item in items:
            if item["kind"] == "card":
                entries.append(dict(item["entry"], meta=item["meta"]))  # tags may have been edited
            else:
                e = wav_entry(item["meta"], item["wav"], lba)
                padded = os.path.join(workdir, f"pad_{lba}.bin")
                with open(e["wav"], "rb") as f, open(padded, "wb") as out:
                    out.write(f.read() + b"\0" * ((-e["size"]) % SECTOR))
                regions.append((lba * SECTOR, padded))
                entries.append(e)
                lba += sectors(e["size"])
        if lba * SECTOR > disk["size"]:
            if emit is None:
                print("Not enough space on the card (use compact, or remove tracks).", flush=True)
            else:
                emit.error("not enough space on the card", "remove tracks, or use compact (`bernard sd` TUI)")
            return False
        directory = os.path.join(workdir, "directory.bin")
        with open(directory, "wb") as f:
            f.write(make_directory(entries, lba))
        for index, (offset, path) in enumerate(regions):
            say(80 + index * 12 // max(1, len(regions)),
                f"writing {os.path.getsize(path) / 1e6:.1f} MB at sector {offset // SECTOR}...")
            dev_write(device, offset, path, progress=True)
        say(92, "writing the directory...")
        dev_write(device, 0, directory)  # last: until here the old directory stays valid
        ok = True
        to_check = regions + [(0, directory)]
        for index, (off, path) in enumerate(to_check):
            say(94 + index * 5 // len(to_check), f"verifying {index + 1}/{len(to_check)}")
            if not verify(device, off, path):
                ok = False
                break
    subprocess.run(["sync"])
    if ok:
        if emit is None:
            print("OK: written and verified. You can remove the card.", flush=True)
        else:
            emit.log("written and verified, you can remove the card")
    elif emit is None:
        print("VERIFY FAILED: data read back differs", flush=True)
    else:
        emit.error("VERIFY FAILED: data read back differs", "try another card or another reader")
    if ok and emit is None:
        print_directory(device)
    return ok


# ---------------------------------------------------------------- TUI

def fmt_time(seconds):
    if seconds is None:
        return "  ?:??"
    return f"{int(seconds) // 60:3d}:{int(seconds) % 60:02d}"


class Tui:
    def __init__(self, scr, folder):
        self.scr = scr
        self.folder = folder
        curses.curs_set(0)
        curses.use_default_colors()
        for i, color in enumerate((curses.COLOR_GREEN, curses.COLOR_YELLOW, curses.COLOR_RED, curses.COLOR_CYAN), 1):
            curses.init_pair(i, color, -1)

    def put(self, y, x, text, attr=0):
        h, w = self.scr.getmaxyx()
        if 0 <= y < h and x < w:
            self.scr.addnstr(y, x, text, max(0, w - x - 1), attr)

    def frame(self, title, help_line):
        self.scr.erase()
        self.put(0, 0, f" bonus_pcb SD card -- {title} ", curses.A_REVERSE | curses.A_BOLD)
        h, _ = self.scr.getmaxyx()
        self.put(h - 1, 0, help_line, curses.A_DIM)

    def message(self, title, text):
        self.frame(title, "any key")
        for i, line in enumerate(text.splitlines()):
            self.put(2 + i, 2, line)
        self.scr.refresh()
        self.scr.getch()

    def status(self, text):
        h, _ = self.scr.getmaxyx()
        self.put(h - 2, 2, " " * 200)
        self.put(h - 2, 2, text, curses.color_pair(2))
        self.scr.refresh()

    def edit_line(self, y, label, value, limit):
        """Small line editor: printable keys, backspace, ENTER keeps, ESC cancels."""
        curses.curs_set(1)
        text = value
        while True:
            self.put(y, 4, " " * 120)
            self.put(y, 4, f"{label:>7}: {text}", curses.A_REVERSE)
            self.scr.move(y, 4 + 9 + len(text))
            self.scr.refresh()
            k = self.scr.get_wch()
            if k in ("\n", "\r", curses.KEY_ENTER):
                break
            if k == "\x1b":
                text = value
                break
            if k in (curses.KEY_BACKSPACE, "\x7f", "\b"):
                text = text[:-1]
            elif isinstance(k, str) and k.isprintable() and len(text) < limit:
                text += k
        curses.curs_set(0)
        return to_ascii(text, limit)

    def edit_meta(self, item, durations):
        self.frame("edit metadata", "ENTER keep/next field  ESC undo the field  (accents are transliterated)")
        meta = dict(item["meta"])
        self.put(2, 2, os.path.basename(item["path"]) if item["kind"] == "file" else "track already on the card")
        for i, (name, size) in enumerate(FIELDS):
            self.put(4 + i, 4, f"{name:>7}: {meta[name]}")
        for i, (name, size) in enumerate(FIELDS):
            meta[name] = self.edit_line(4 + i, name, meta[name], size - 1)
        if any(meta[n] != item["meta"][n] for n, _ in FIELDS):
            meta["source"] = "edited"
        item["meta"] = meta

    def lookup(self, items, durations, which, mode):
        """mode 'mb' (MusicBrainz text search) or 'fp' (fingerprint), on items[which]."""
        found = 0
        for n, item in enumerate(which):
            label = meta_line(item["meta"])[:60]
            self.status(f"[{n + 1}/{len(which)}] {'recognizing' if mode == 'fp' else 'MusicBrainz'}: {label}...")
            try:
                if mode == "fp":
                    if item["kind"] != "file":
                        msg = "recognition needs the source file (tracks already on the card: use l)"
                        meta = None
                    else:
                        meta, msg = recognize(item["path"], durations.get(item["path"]), item["meta"])
                else:
                    meta = musicbrainz_lookup(item["meta"], item_seconds(item, durations))
                    msg = "no match" if meta is None else "ok"
            except Exception as e:  # network, service changes (unofficial Shazam client)...
                meta, msg = None, f"lookup error: {e}"
            if meta:
                item["meta"] = meta
                found += 1
            elif len(which) == 1:
                return f"{label}: {msg}"
            if mode == "fp" and meta is None and msg.startswith("shazamio missing"):
                return msg  # setup problem: same answer for every track
        return f"{found}/{len(which)} track(s) updated"

    def choose_card(self):
        sel = 0
        while True:
            disks = removable_disks()
            self.frame("1/4 choose the card", "up/down  ENTER use this card  r rescan  q quit")
            self.put(2, 2, "Removable disks (the system disk is never listed):", curses.A_BOLD)
            if not disks:
                self.put(4, 4, "none: insert the card in the reader, then r", curses.color_pair(3))
            sel = min(sel, max(0, len(disks) - 1))
            for i, d in enumerate(disks):
                self.put(4 + i, 4, describe(d), curses.A_REVERSE if i == sel else 0)
            self.scr.refresh()
            k = self.scr.getch()
            if k in (curses.KEY_UP, ord("k")):
                sel = max(0, sel - 1)
            elif k in (curses.KEY_DOWN, ord("j")):
                sel = min(len(disks) - 1, sel + 1) if disks else 0
            elif k in (10, 13, curses.KEY_ENTER) and disks:
                return disks[sel]
            elif k == ord("q"):
                return None

    def pick(self, files, durations, metas, on_card):
        selected = set()
        cur, top = 0, 0
        while True:
            h, _ = self.scr.getmaxyx()
            rows = h - 5
            total = sum(durations[f] or 0 for f in selected)
            self.frame(f"2/4 add files from {self.folder} ({len(selected)} selected, {fmt_time(total).strip()})",
                       "up/down  SPACE select  a all/none  ENTER next (even with nothing: keep/reorder)  q quit")
            self.put(1, 2, f"{on_card} track(s) already on the card, kept unless you remove them in the next step",
                     curses.color_pair(4))
            if not files:
                self.put(3, 4, "no audio file in this folder")
            top = min(max(top, cur - rows + 1), cur)
            for i, f in enumerate(files[top:top + rows]):
                idx = top + i
                mark = "[x]" if f in selected else "[ ]"
                attr = (curses.A_REVERSE if idx == cur else 0) | (curses.color_pair(1) if f in selected else 0)
                tag = "" if metas[f]["source"] == "tags" else "  (no tags)"
                self.put(3 + i, 2, f"{mark} {fmt_time(durations[f])}  {os.path.basename(f)}{tag}", attr)
            self.scr.refresh()
            k = self.scr.getch()
            if k in (curses.KEY_UP, ord("k")):
                cur = max(0, cur - 1)
            elif k in (curses.KEY_DOWN, ord("j")):
                cur = min(max(0, len(files) - 1), cur + 1)
            elif k == ord(" ") and files:
                selected.symmetric_difference_update({files[cur]})
                cur = min(len(files) - 1, cur + 1)
            elif k == ord("a"):
                selected = set() if len(selected) == len(files) else set(files)
            elif k in (10, 13, curses.KEY_ENTER):
                return [f for f in files if f in selected]
            elif k == ord("q"):
                return None

    def order(self, items, durations):
        cur, top, note = 0, 0, ""
        while True:
            h, w = self.scr.getmaxyx()
            rows = h - 6
            self.frame(f"3/4 playlist ({len(items)} tracks)",
                       "u/d move  x remove  e edit tags  l/L MusicBrainz this/all  f/F recognize this/all  "
                       "ENTER next  b back  q quit")
            top = min(max(top, cur - rows + 1), cur)
            for i, item in enumerate(items[top:top + rows]):
                idx = top + i
                tag = "[card]" if item["kind"] == "card" else "[new] "
                color = curses.color_pair(4) if item["kind"] == "card" else curses.color_pair(1)
                src = item["meta"].get("source", "")
                line = f"{idx + 1:3d}. {tag} {fmt_time(item_seconds(item, durations))}  {meta_line(item['meta'])}"
                self.put(2 + i, 2, line[:max(10, w - 24)].ljust(max(10, w - 24)) + f" {src}",
                         (curses.A_REVERSE if idx == cur else 0) | color)
            if not items:
                self.put(2, 4, "empty playlist: b to go back")
            if note:
                self.put(h - 2, 2, note, curses.color_pair(2))
            self.scr.refresh()
            k = self.scr.getch()
            note = ""
            if k in (curses.KEY_UP, ord("k")):
                cur = max(0, cur - 1)
            elif k in (curses.KEY_DOWN, ord("j")):
                cur = min(max(0, len(items) - 1), cur + 1)
            elif k in (ord("u"), ord("+")) and 0 < cur < len(items):
                items[cur - 1], items[cur] = items[cur], items[cur - 1]
                cur -= 1
            elif k in (ord("d"), ord("-")) and cur < len(items) - 1:
                items[cur + 1], items[cur] = items[cur], items[cur + 1]
                cur += 1
            elif k == ord("x") and items:
                items.pop(cur)
                cur = min(cur, max(0, len(items) - 1))
            elif k == ord("e") and items:
                self.edit_meta(items[cur], durations)
            elif k in (ord("l"), ord("f")) and items:
                note = self.lookup(items, durations, [items[cur]], "mb" if k == ord("l") else "fp")
            elif k in (ord("L"), ord("F")) and items:
                note = self.lookup(items, durations, items, "mb" if k == ord("L") else "fp")
            elif k in (10, 13, curses.KEY_ENTER) and items:
                return items
            elif k == ord("b"):
                return "back"
            elif k == ord("q"):
                return None

    def summary(self, disk, items, header, entries, durations):
        normalize, compact = True, False
        while True:
            st = plan_stats(items, header, entries, durations, compact)
            kept = sum(1 for i in items if i["kind"] == "card")
            new = len(items) - kept
            total = sum(item_seconds(i, durations) or 0 for i in items)
            self.frame("4/4 summary", "n normalize on/off  c compact on/off  ENTER convert + burn  b back  q quit")
            lines = [
                (f"card {describe(disk)}", curses.A_BOLD),
                (f"playlist: {len(items)} tracks, {fmt_time(total).strip()}  ({kept} kept from the card, {new} new, "
                 f"{len(entries) - kept} removed)", 0),
                ("", 0),
                (f"mode: {st['mode'].upper()}" + ("  (no bonus_pcb directory on the card: it is fully rewritten)"
                                                  if header is None else ""),
                 curses.color_pair(2 if st["mode"] == "full" else 1)),
                (f"to write: {st['write'] / 1e6:.0f} MB, card used up to {st['end'] / 1e6:.0f} MB of "
                 f"{disk['size'] / 1e6:.0f} MB", 0),
            ]
            if header is not None:
                lines.append((f"space lost by removed tracks: {st['wasted'] / 1e6:.0f} MB "
                              f"(compact {'ON: rewrites everything contiguously' if compact else 'off'})",
                              curses.color_pair(2 if compact else 0)))
            lines.append((f"volume normalization of new tracks (EBU R128 -16 LUFS, peaks -1.5 dB): "
                          f"{'ON' if normalize else 'off'}", 0))
            untagged = sum(1 for i in items if not i["meta"].get("artist"))
            if untagged:
                lines.append((f"{untagged} track(s) without artist (b back, then l / f / e)", curses.color_pair(2)))
            if st["end"] > disk["size"]:
                lines.append(("DOES NOT FIT on the card", curses.color_pair(3)))
            for i, (text, attr) in enumerate(lines):
                self.put(2 + i, 2, text, attr)
            self.scr.refresh()
            k = self.scr.getch()
            if k == ord("n"):
                normalize = not normalize
            elif k == ord("c") and header is not None:
                compact = not compact
            elif k in (10, 13, curses.KEY_ENTER) and st["end"] <= disk["size"]:
                return normalize, compact
            elif k == ord("b"):
                return "back"
            elif k == ord("q"):
                return None

    def convert_new(self, items, workdir, normalize, durations):
        new = [i for i in items if i["kind"] == "file"]
        for n, item in enumerate(new):
            dst = os.path.join(workdir, f"new_{n:03d}.wav")

            def show(frac, n=n, item=item):
                self.frame("converting", "please wait")
                self.put(2, 2, f"track {n + 1}/{len(new)}: {meta_line(item['meta'])}")
                width = max(10, self.scr.getmaxyx()[1] - 12)
                done = int(frac * width)
                self.put(4, 2, "[" + "#" * done + "." * (width - done) + f"] {frac * 100:3.0f}%")
                self.put(6, 2, f"overall {(n + frac) / len(new) * 100:3.0f}%")
                self.scr.refresh()
            convert(item["path"], dst, normalize, show, durations.get(item["path"]))
            add_info_chunk(dst, item["meta"])
            item["wav"] = dst


def run_tui(folder):
    files = scan_folder(folder)
    print(f"reading {len(files)} audio files in {folder}...", flush=True)
    durations, metas = {}, {}
    for f in files:
        durations[f], tags = probe(f)
        metas[f] = initial_meta(f, tags)
    if not unidecode:
        print("note: unidecode missing (run with uv run): non-latin text is dropped instead of transliterated")
    print("sudo is needed to read and write the card (raw device):", flush=True)
    subprocess.run(["sudo", "-v"], check=True)  # cached for the reads done inside the interface
    plan = {}

    def ui(scr):
        tui = Tui(scr, folder)
        step = "card"
        disk = header = None
        entries, chosen, items = [], [], []
        while True:
            if step == "card":
                disk = tui.choose_card()
                if disk is None:
                    return
                try:
                    header, entries = card_directory(disk["path"])
                except subprocess.CalledProcessError:
                    tui.message("error", "cannot read the card (sudo expired?): restart the script")
                    return
                step = "pick"
            elif step == "pick":
                chosen = tui.pick(files, durations, metas, len(entries))
                if chosen is None:
                    return
                items = [dict(kind="card", entry=e, meta=dict(e["meta"])) for e in entries] + \
                        [dict(kind="file", path=f, meta=dict(metas[f])) for f in chosen]
                step = "order"
            elif step == "order":
                res = tui.order(items, durations)
                if res is None:
                    return
                if res == "back":
                    step = "pick"
                    continue
                items, step = res, "summary"
            elif step == "summary":
                res = tui.summary(disk, items, header, entries, durations)
                if res is None:
                    return
                if res == "back":
                    step = "order"
                    continue
                normalize, compact = res
                workdir = tempfile.mkdtemp(prefix="bonus_sd_")
                try:
                    tui.convert_new(items, workdir, normalize, durations)
                except RuntimeError as e:
                    tui.message("error", str(e))
                    continue
                plan.update(disk=disk, items=items, header=header, workdir=workdir, compact=compact)
                return

    curses.wrapper(ui)
    if not plan:
        print("nothing done")
        return
    try:
        burn(plan["disk"], plan["items"], plan["header"], plan["workdir"], plan["compact"])
    finally:
        shutil.rmtree(plan["workdir"], ignore_errors=True)


def plan_meta(entry):
    """A plan entry's names ({"meta": {"title", "artist", "album", "source"}}), ready for the
    card, or None when the plan gives none (the file's tags, or the card's names, stay)."""
    meta = entry.get("meta") if isinstance(entry, dict) else None
    if not isinstance(meta, dict) or not meta.get("title"):
        return None
    return clean_meta({name: str(meta.get(name) or "") for name, _ in FIELDS}
                      | {"source": str(meta.get("source") or "edited")})


def tags_events(args, emit):
    """`bernard --json sd tags`: the names of each file (and with --auto, the best ones found
    online), as one "tags" state per song. Without files: --title / --artist, a song already
    on the card (MusicBrainz text search only)."""
    songs = [(path, None) for path in args.files]
    if not songs:
        songs = [(None, {"title": args.title or "", "artist": args.artist or "", "album": args.album or "",
                         "source": "card"})]
    for path, meta in songs:
        duration = args.duration
        if path:
            duration, tags = probe(path)
            meta = initial_meta(path, tags)
        mode = "recognize" if args.again else "auto"
        meta, message = (enrich(path, meta, duration, mode) if args.auto else (clean_meta(meta), "from the file"))
        emit.state("tags", f"{os.path.basename(path) if path else 'card'}: {meta_line(meta)} ({meta['source']})",
                   path=path, title=meta["title"], artist=meta["artist"], album=meta["album"],
                   source=meta["source"], duration=duration, message=message)
    emit.done()


def burn_files(args, emit):
    """`bernard sd burn`. With --plan: a JSON list, in the final order, of the tracks to keep
    ({"kind": "card", "lba": ...}, read back from the card's directory) and the files to add
    ({"kind": "file", "path": ...}) — the UI's flow, the same as the TUI. Without it: the
    positional files, replacing everything on the card. The caller confirms (a terminal user
    types the device name, the UI confirms with the disk name and size, then passes --yes)."""
    disk = next((d for d in removable_disks() if d["path"] == args.device), None)
    if disk is None:
        emit.error(f"{args.device} is not a disk a burn would accept",
                   "bernard sd devices lists them")
        emit.done(False)
        return False
    if not args.yes:
        name = os.path.basename(disk["path"])
        if not sys.stdin.isatty():
            emit.error("refusing to burn without a confirmation", "--yes, or run it in a terminal")
            emit.done(False)
            return False
        print(f"FULL REWRITE on {describe(disk)}")
        if input(f"Type the device name ({name}) to confirm, anything else cancels: ").strip() != name:
            emit.log("cancelled, nothing written")
            emit.done(False)
            return False
    if not ensure_admin(emit):
        emit.done(False)
        return False
    for part in disk["parts"]:  # a mounted card would read back stale data
        subprocess.run(["udisksctl", "unmount", "-b", part], capture_output=True)
    items, header = [], None
    if args.plan:
        try:
            plan = (args.plan if isinstance(args.plan, list)
                    else json.loads(sys.stdin.readline() if args.plan == "-" else Path(args.plan).read_text()))
        except (OSError, ValueError) as error:
            emit.error(f"cannot read the plan: {error}")
            emit.done(False)
            return False
        header, entries = card_directory(disk["path"])  # (None, []) on a card without a directory
        for entry in plan:
            names = plan_meta(entry)  # the names the UI found or the user typed, if any
            if entry.get("kind") == "card":
                kept = next((e for e in entries if e["lba"] == entry.get("lba")), None)
                if kept is None:
                    emit.error("the card no longer has a track the plan keeps (read the card again)")
                    emit.done(False)
                    return False
                items.append(dict(kind="card", entry=kept, meta=names or dict(kept["meta"])))
            elif entry.get("kind") == "file":
                items.append(dict(kind="file", path=entry["path"], **({"meta": names} if names else {})))
            else:
                emit.error(f"bad plan entry: {entry}")
                emit.done(False)
                return False
    else:
        items = [dict(kind="file", path=p) for p in args.files]
    if not items:
        emit.error("nothing to put on the card")
        emit.done(False)
        return False
    workdir = tempfile.mkdtemp(prefix="bonus_sd_")
    try:
        started = time.monotonic()
        new = [i for i in items if i["kind"] == "file"]
        for n, item in enumerate(new):
            dst = os.path.join(workdir, f"new_{n:03d}.wav")
            duration, tags = probe(item["path"])
            item["meta"] = item.get("meta") or initial_meta(item["path"], tags)
            emit.log(f"{os.path.basename(item['path'])}: {meta_line(item['meta'])}")
            convert(item["path"], dst, not args.no_normalize,
                    lambda frac, n=n, total=len(new), src=item["path"], started=started: emit.progress(
                        int((n + frac) / total * 80), f"converting {os.path.basename(src)} ({n + 1}/{total})",
                        eta=round((time.monotonic() - started) / (n + frac) * (total - n - frac))
                        if n >= 1 and frac > 0 else None),
                    duration=duration)
            add_info_chunk(dst, item["meta"])  # the tags in the WAV too, like the TUI and build
            item["wav"] = dst
        emit.progress(82, "writing the card")
        ok = burn(disk, items, header, workdir, compact=False, emit=emit, confirm=False)
        if ok:
            emit.progress(100, "done")
        emit.done(ok)
        return ok
    except (RuntimeError, subprocess.CalledProcessError, OSError) as error:
        emit.error(f"the burn failed: {error}")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)  # the converted WAVs: GBs for a full card
    emit.done(False)
    return False


def inspect_events(source, emit):
    """`bernard sd inspect --json`: the card's directory as events, for the UI."""
    if source.startswith("/dev/") and not ensure_admin(emit):
        emit.done(False)
        return False
    try:
        head, entries = read_directory(read_head(source, interactive=False))
    except ValueError:  # not a bonus card: no directory
        head, entries = None, []
    except subprocess.CalledProcessError:
        emit.error(f"reading {source} needs sudo", "run `sudo -v` in a terminal, then try again")
        emit.done(False)
        return False
    if head is None:
        emit.state("card", "no bonus card directory", directory=False)
    else:
        emit.state("card", f"{head['count']} tracks, {head['total_sectors'] * SECTOR / 1e6:.1f} MB used",
                   directory=True, count=head["count"], used=head["total_sectors"] * SECTOR)
    for index, e in enumerate(entries):
        emit.state("track", meta_line(e["meta"]), index=index,
                   title=e["meta"].get("title", ""), artist=e["meta"].get("artist", ""),
                   album=e["meta"].get("album", ""),
                   duration_ms=e["duration_ms"], lba=e["lba"], size=e["size"])
    emit.done()
    return True


def sd_session(emit):
    """`bernard --json sd session`: one process for the UI's whole card session, so
    ONE sudo prompt (sudo tickets are per parent process), asked at the first command
    that touches the card — never while merely looking for one. Requests arrive one
    per line on stdin and each one's events end with their own done:

        {"cmd": "devices"}
        {"cmd": "inspect", "source": "/dev/sdX"}
        {"cmd": "burn", "device": "/dev/sdX", "plan": [...], "no_normalize": false}
        {"cmd": "quit"}
    """
    while True:
        line = sys.stdin.readline()
        if not line:
            return  # the UI closed
        try:
            request = json.loads(line)
        except ValueError:
            emit.error(f"bad request: {line.strip()}", "one JSON object per line")
            emit.done(False)
            continue
        cmd = request.get("cmd") if isinstance(request, dict) else request
        if cmd == "quit":
            emit.done()
            return
        if cmd == "devices":
            for d in removable_disks():
                emit.state("disk", describe(d), path=d["path"], size=d["size"],
                           model=d["model"], tran=d["tran"], mounts=d["mounts"])
            emit.done()
        elif cmd == "inspect":
            inspect_events(request["source"], emit)  # emits its own done
        elif cmd == "burn":
            burn_files(argparse.Namespace(device=request.get("device", ""),
                                          plan=request.get("plan"),
                                          yes=True,
                                          no_normalize=bool(request.get("no_normalize")),
                                          files=request.get("files") or []), emit)
        else:
            emit.error(f"unknown session command: {cmd!r}", "devices | inspect | burn | quit")
            emit.done(False)


def main(argv=None):
    """`bernard sd [...]`: argv without the program and command names."""
    argv = list(sys.argv[1:] if argv is None else argv)
    emit = Emitter(argv[:1] == ["--json"])
    if emit.json_mode:
        argv = argv[1:]
    if argv and argv[0] in ("build", "inspect", "devices", "tags", "burn", "session"):
        ap = argparse.ArgumentParser(prog="bernard sd", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        sub = ap.add_subparsers(dest="cmd", required=True)
        b = sub.add_parser("build", help="convert files and build an image file (no disk access)")
        b.add_argument("--out", required=True)
        b.add_argument("--no-normalize", action="store_true")
        b.add_argument("files", nargs="+")
        i = sub.add_parser("inspect", help="print the directory of an image or a card")
        i.add_argument("source")
        sub.add_parser("devices", help="list the disks a burn would accept")
        t = sub.add_parser("tags", help="show the metadata the tool finds for files")
        t.add_argument("--musicbrainz", action="store_true", help="also search MusicBrainz")
        t.add_argument("--shazam", action="store_true", help="also recognize with Shazam (no key)")
        t.add_argument("--acoustid", action="store_true", help="also fingerprint (fpcalc + ACOUSTID_KEY)")
        t.add_argument("--auto", action="store_true",
                       help="the best names found, as the UI does: tags kept when complete, else audio "
                            "recognition then MusicBrainz")
        t.add_argument("--again", action="store_true",
                       help="with --auto: ask the services even when the tags are complete")
        t.add_argument("--title", help="without files: a song already on the card (with --artist, --duration)")
        t.add_argument("--artist")
        t.add_argument("--album")
        t.add_argument("--duration", type=float, help="seconds: tells versions apart on MusicBrainz")
        t.add_argument("files", nargs="*")
        burn = sub.add_parser("burn", help="put files on the card (sudo); keeps the card's tracks with --plan")
        burn.add_argument("--device", required=True, help="the disk to write, from `bernard sd devices`")
        burn.add_argument("--no-normalize", action="store_true")
        burn.add_argument("--yes", action="store_true",
                          help="skip the confirmation that types the device name (the UI confirms itself)")
        burn.add_argument("--plan", metavar="FILE",
                          help="a JSON list, in the final order: {\"kind\": \"card\", \"lba\": ...} keeps a track "
                               "of the card, {\"kind\": \"file\", \"path\": ...} adds one; '-' reads it on stdin "
                               "(the UI)")
        burn.add_argument("files", nargs="*", help="without --plan: these files, replacing everything on the card")
        sub.add_parser("session", help="the UI's card session: requests on stdin, one sudo prompt")
        args = ap.parse_args(argv)
        if args.cmd == "devices":
            disks = removable_disks()
            if emit.json_mode:
                for d in disks:
                    emit.state("disk", describe(d), path=d["path"], size=d["size"],
                               model=d["model"], tran=d["tran"], mounts=d["mounts"])
            else:
                print("\n".join(describe(d) for d in disks) if disks else "no removable disk")
            emit.done()
        elif args.cmd == "burn":
            ok = burn_files(args, emit)
            sys.exit(0 if ok else 1)
        elif args.cmd == "session":
            sd_session(emit)
        elif args.cmd == "inspect":
            if emit.json_mode:
                sys.exit(0 if inspect_events(args.source, emit) else 1)
            print_directory(args.source)
        elif args.cmd == "tags" and (emit.json_mode or not args.files):
            if not args.files and not args.title:
                ap.error("tags: files, or --title for a song already on the card")
            tags_events(args, emit)
        elif args.cmd == "tags":
            for f in args.files:
                duration, tags = probe(f)
                meta = initial_meta(f, tags)
                print(f"{os.path.basename(f)}\n  {meta['source']:>16}: {meta_line(meta)}")
                if args.musicbrainz:
                    found = musicbrainz_lookup(meta, duration)
                    print(f"  {'MusicBrainz':>16}: {meta_line(found) + '  (' + found['source'] + ')' if found else 'no match'}")
                if args.shazam:
                    found, msg = shazam_lookup(f, duration, meta)
                    print(f"  {'Shazam':>16}: {meta_line(found) + '  (' + found['source'] + ')' if found else msg}")
                if args.acoustid:
                    found, msg = acoustid_lookup(f)
                    print(f"  {'AcoustID':>16}: {meta_line(found) + '  (' + found['source'] + ')' if found else msg}")
                if args.auto:
                    found, msg = enrich(f, meta, duration)
                    print(f"  {'auto':>16}: {meta_line(found)}  ({found['source']}; {msg})")
        else:
            workdir = tempfile.mkdtemp(prefix="bonus_sd_")
            try:
                tracks = []
                for n, src in enumerate(args.files):
                    dst = os.path.join(workdir, f"{n:03d}.wav")
                    duration, tags = probe(src)
                    meta = initial_meta(src, tags)
                    print(f"converting {src} -> {meta_line(meta)}", flush=True)
                    convert(src, dst, not args.no_normalize, duration=duration)
                    add_info_chunk(dst, meta)
                    tracks.append((meta, dst))
                size = build_image(tracks, args.out)
            finally:
                shutil.rmtree(workdir, ignore_errors=True)
            print(f"{args.out}: {size / 1e6:.1f} MB")
            print_directory(args.out)
        return
    ap = argparse.ArgumentParser(prog="bernard sd", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="?", default=".", help="folder with the audio files (default: current)")
    args = ap.parse_args(argv)
    run_tui(os.path.abspath(args.folder))


if __name__ == "__main__":
    main()
