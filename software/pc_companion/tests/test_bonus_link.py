"""The bonus link protocol, no board needed."""
import struct

from bernard.protocol import bonus_link as link


def music_payload(status=1, position=5, duration=200, title=b"Title", artist=b"Artist"):
    return struct.pack("<BHH", status, position, duration) + title.ljust(64, b"\0") + artist.ljust(64, b"\0")


def test_encode():
    assert link.encode(link.MainFrame.PLAY) == bytes([0xA5, 0x82, 0])
    assert link.volume(120) == bytes([0xA5, 0x86, 1, 120])


def test_parser_frame_split_and_noise():
    parser = link.Parser()
    frame = link.encode(link.BonusFrame.MUSIC_STATE, music_payload())
    assert parser.feed(b"noise" + frame[:10]) == []
    frames = parser.feed(frame[10:] + link.encode(link.BonusFrame.SD_CARD_INSERTED))
    assert [f.type for f in frames] == [link.BonusFrame.MUSIC_STATE, link.BonusFrame.SD_CARD_INSERTED]


def test_music_state_decode():
    state = link.MusicState.decode(music_payload())
    assert (state.status, state.position, state.duration, state.title, state.artist) == \
        (link.MusicStatus.PLAYING, 5, 200, "Title", "Artist")


def test_music_state_size_matches_firmware():
    assert link.MusicState.LAYOUT.size == 133  # sizeof(bonus_music_state_t)
