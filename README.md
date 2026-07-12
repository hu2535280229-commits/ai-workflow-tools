# ai-workflow-tools

Local Codex skills for media workflows.

## One-command installation (macOS/Linux)

Clone or download this repository, then run:

```bash
./install.sh --yes
```

The installer:

- installs `ffmpeg` and `ffprobe` with Homebrew, `apt-get`, `dnf`, or `pacman` when they are missing;
- installs `media-asset-finder` into `~/.codex/skills/media-asset-finder` (or `$CODEX_HOME/skills`);
- never changes the original media files.

If you want to install the skill without FFmpeg, use `./install.sh --skip-ffmpeg`.
Use `./install.sh --force --yes` only when intentionally replacing an existing installation.

## Use the skill

Start a new Codex turn and write, for example:

```text
使用 $media-asset-finder。在 /Volumes/Footage 中找出黄昏海边、有人向右走、横屏、至少 8 秒的视频。
```

FFmpeg is used to read video metadata and generate representative frames. Without it,
the skill can still index files but video visual search is less accurate.
