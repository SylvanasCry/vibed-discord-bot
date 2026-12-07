# Forsaken FM

Forsaken FM is a Discord radio bot that runs around the clock on a production server. These rules
are for any AI agent working in this repository or on that server.

## Production Server

The server is live: people are listening to the bot while you work. Treat every change on it as a
change to a running service.

- **Ask the human first.** Before any command that changes something on the server (uploads,
  deletions, renames, restarts, package installs, config edits), say what you are going to run and
  wait for a yes. Reading is fine: `df -h`, `ls`, `journalctl -u radio-bot`.
- **The music library is live data.** Every subfolder of the library
  (`/srv/forsaken-fm-music/playlists/`, shown as `/playlists/` over SFTP) is a playlist, and the bot
  rescans it every 30 seconds. Put only finished audio files there (`.mp3`, `.flac`, `.m4a`,
  `.ogg`). Never put test, temporary or synthetic files there, not even for a minute and not even
  with an extension the bot ignores.
- **Run tests somewhere else.** Speed tests, permission checks and scratch files go to your home
  directory or `/tmp` on the server, never into the music library or the bot's folder. Delete them
  when you are done. To measure the link, use one file in your home directory or `iperf3`.
- **Mind the disk.** The disk is small. Check `df -h` before a large upload; a full disk breaks the
  bot's database and its logs, not only the music.
- **Do not touch other people's tracks.** Do not delete, rename or overwrite files you did not
  upload unless the human asks for it.
- **Restart only through the service:** `sudo systemctl restart radio-bot`. Do not start the bot by
  hand on the server.
- **Deploys and releases are done by the maintainers.** Do not pull code into the bot's folder on
  the server, and do not push to `forsaken-fm` or `main` or create tags: open a pull request into
  `forsaken-fm` instead.

## Secrets

- Never read, print or copy the bot's `.env` or its `DISCORD_TOKEN`, on the server or locally.
- Never run a local copy of the bot with the production token: two bots with one token fight over
  the voice connection. Use your own Discord application and token for testing.
