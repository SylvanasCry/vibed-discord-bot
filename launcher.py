"""
Start bot.py with two voice timing fixes for discord.py 2.7.1.

1. RTP timestamps follow real time across playback gaps.
   discord.py advances the RTP timestamp by exactly one frame per packet, so
   the ~1 s gap between tracks (old ffmpeg torn down, new one started) looks
   to listeners like 1 s of network delay. Their jitter buffer then grows and
   shrinks over the next seconds, heard as the tempo speeding up and slowing
   down. Advancing the timestamp by the real gap turns it into plain silence.

2. The playback clock starts after the first audio frame is read.
   AudioPlayer starts its clock before the first read, which blocks while
   ffmpeg starts up, then sends the missed frames back to back to catch up.
   That burst disturbs the listeners' jitter buffer as well.

It also turns every subfolder of MUSIC_LIBRARY_ROOT (set in .env) into a
playlist for !folders / !switch, rescanned every 30 seconds, so a folder
uploaded over SFTP shows up without a restart or MUSIC_FOLDERS_JSON edits.

bot.py and the installed discord.py stay unchanged.
"""

import json
import logging
import os
import runpy
import sys
import threading
import time
from pathlib import Path

import discord
import discord.opus
import discord.player
import discord.voice_client

log = logging.getLogger("radio-bot.launcher")

APP_DIR = Path(__file__).resolve().parent
PLAYLIST_RESCAN_SECONDS = 30
GAP_THRESHOLD_SECONDS = 0.2
FRAME_SECONDS = discord.opus.Encoder.FRAME_LENGTH / 1000.0
SAMPLES_PER_FRAME = discord.opus.Encoder.SAMPLES_PER_FRAME
RTP_TIMESTAMP_LIMIT = 4294967295

_original_send_audio_packet = discord.voice_client.VoiceClient.send_audio_packet
_original_player_init = discord.player.AudioPlayer.__init__


def _send_audio_packet(self, data, *, encode=True):
    now = time.perf_counter()
    last_sent_at = getattr(self, "_last_packet_sent_at", None)
    if last_sent_at is not None and now - last_sent_at > GAP_THRESHOLD_SECONDS:
        skipped_frames = int((now - last_sent_at) / FRAME_SECONDS) - 1
        self.checked_add("timestamp", SAMPLES_PER_FRAME * skipped_frames, RTP_TIMESTAMP_LIMIT)
        log.info("Bridged a %.2f s playback gap in RTP timestamps", now - last_sent_at)
    self._last_packet_sent_at = now
    return _original_send_audio_packet(self, data, encode=encode)


def _player_init(self, source, client, *, after=None):
    _original_player_init(self, source, client, after=after)
    player = self

    def read_first_frame():
        # Drop this override so later frames use the source's own read().
        del source.read
        data = source.read()
        player._start = time.perf_counter()
        return data

    source.read = read_first_frame


def discover_playlists(root: Path) -> dict[str, str]:
    """
    Map each visible subfolder name of *root* to its absolute path, sorted by name.
    """
    if not root.is_dir():
        return {}
    return {
        entry.name: str(entry.resolve())
        for entry in sorted(root.iterdir(), key=lambda e: e.name.lower())
        if entry.is_dir() and not entry.name.startswith(".")
    }


def keep_playlists_fresh(root: Path) -> None:
    """
    Replace config.MUSIC_FOLDERS whenever the set of playlist folders changes.

    bot.py reads config.MUSIC_FOLDERS on every !folders / !switch call, so
    swapping the dict is enough for new or removed folders to take effect.
    """
    while True:
        time.sleep(PLAYLIST_RESCAN_SECONDS)
        config = sys.modules.get("config")
        if config is None:
            continue
        try:
            playlists = discover_playlists(root)
        except OSError:
            log.exception("Could not rescan playlists in %s", root)
            continue
        if playlists != config.MUSIC_FOLDERS:
            log.info("Playlists updated: %s", ", ".join(playlists) or "(none)")
            config.MUSIC_FOLDERS = playlists


def enable_playlist_discovery() -> None:
    from dotenv import dotenv_values

    configured_root = dotenv_values(APP_DIR / ".env").get("MUSIC_LIBRARY_ROOT")
    if not configured_root:
        return
    root = (APP_DIR / configured_root).resolve()
    # config.py reads this at import; load_dotenv() keeps an existing value.
    os.environ["MUSIC_FOLDERS_JSON"] = json.dumps(discover_playlists(root))
    threading.Thread(target=keep_playlists_fresh, args=(root,), daemon=True, name="playlist-rescan").start()


if discord.__version__ != "2.7.1":
    log.warning(
        "Voice timing fixes were written for discord.py 2.7.1, found %s",
        discord.__version__,
    )

discord.voice_client.VoiceClient.send_audio_packet = _send_audio_packet
discord.player.AudioPlayer.__init__ = _player_init
enable_playlist_discovery()

runpy.run_path(str(APP_DIR / "bot.py"), run_name="__main__")
