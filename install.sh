#!/usr/bin/env bash
# Install the media-asset-finder skill and its optional FFmpeg dependency.
# Supported package managers: Homebrew (macOS), apt-get, dnf, and pacman (Linux).

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CODEX_HOME_DIR="${CODEX_HOME:-$HOME/.codex}"
SKILL_SOURCE="$ROOT_DIR/media-asset-finder"
SKILL_DEST="$CODEX_HOME_DIR/skills/media-asset-finder"
SKIP_FFMPEG=0
FORCE=0
ASSUME_YES=0

usage() {
  cat <<'EOF'
Usage: ./install.sh [options]

Install media-asset-finder into ~/.codex/skills and install FFmpeg when needed.

Options:
  --skip-ffmpeg  Install the skill without installing FFmpeg.
  --force        Replace an existing media-asset-finder installation.
  --yes          Accept package-manager prompts automatically.
  -h, --help     Show this help.
EOF
}

confirm() {
  local prompt="$1"
  if [[ "$ASSUME_YES" == "1" ]]; then
    return 0
  fi
  if [[ ! -t 0 ]]; then
    echo "Non-interactive shell: rerun with --yes to install dependencies." >&2
    return 1
  fi
  read -r -p "$prompt [y/N] " answer
  [[ "$answer" == "y" || "$answer" == "Y" || "$answer" == "yes" || "$answer" == "YES" ]]
}

install_ffmpeg() {
  if command -v ffmpeg >/dev/null 2>&1 && command -v ffprobe >/dev/null 2>&1; then
    echo "FFmpeg already available: $(command -v ffmpeg)"
    return 0
  fi

  if [[ "$SKIP_FFMPEG" == "1" ]]; then
    echo "Skipping FFmpeg (--skip-ffmpeg). Video preview quality will be limited."
    return 0
  fi

  case "$(uname -s)" in
    Darwin)
      if ! command -v brew >/dev/null 2>&1; then
        echo "Homebrew is required on macOS. Install it from https://brew.sh, then rerun this script." >&2
        return 1
      fi
      confirm "FFmpeg is missing. Install it with Homebrew?" || return 1
      brew install ffmpeg
      ;;
    Linux)
      if command -v apt-get >/dev/null 2>&1; then
        confirm "FFmpeg is missing. Install it with apt-get?" || return 1
        sudo apt-get update
        sudo apt-get install -y ffmpeg
      elif command -v dnf >/dev/null 2>&1; then
        confirm "FFmpeg is missing. Install it with dnf?" || return 1
        sudo dnf install -y ffmpeg
      elif command -v pacman >/dev/null 2>&1; then
        confirm "FFmpeg is missing. Install it with pacman?" || return 1
        sudo pacman -Sy --noconfirm ffmpeg
      else
        echo "No supported Linux package manager found. Install ffmpeg and ffprobe manually." >&2
        return 1
      fi
      ;;
    *)
      echo "Unsupported OS: install ffmpeg and ffprobe manually, then rerun with --skip-ffmpeg." >&2
      return 1
      ;;
  esac

  if ! command -v ffmpeg >/dev/null 2>&1 || ! command -v ffprobe >/dev/null 2>&1; then
    echo "FFmpeg installation did not provide both ffmpeg and ffprobe." >&2
    return 1
  fi
  echo "FFmpeg ready: $(ffmpeg -version | head -n 1)"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --skip-ffmpeg) SKIP_FFMPEG=1 ;;
    --force) FORCE=1 ;;
    --yes) ASSUME_YES=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

if [[ ! -f "$SKILL_SOURCE/SKILL.md" ]]; then
  echo "Skill source not found: $SKILL_SOURCE" >&2
  exit 2
fi

install_ffmpeg

mkdir -p "$(dirname "$SKILL_DEST")"
if [[ -e "$SKILL_DEST" && "$FORCE" != "1" ]]; then
  echo "Skill already exists: $SKILL_DEST" >&2
  echo "Use --force only if you intend to replace it." >&2
  exit 3
fi

temporary_dir="$(mktemp -d "${TMPDIR:-/tmp}/media-asset-finder-install.XXXXXX")"
cleanup() { rm -rf "$temporary_dir"; }
trap cleanup EXIT
cp -R "$SKILL_SOURCE" "$temporary_dir/media-asset-finder"

if [[ -e "$SKILL_DEST" ]]; then
  rm -rf "$SKILL_DEST"
fi
mv "$temporary_dir/media-asset-finder" "$SKILL_DEST"
chmod +x "$SKILL_DEST"/scripts/*.py

echo "Installed media-asset-finder at: $SKILL_DEST"
echo "Start a new Codex turn and ask: Use \$media-asset-finder to find ..."
