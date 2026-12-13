#!/usr/bin/env sh
# macOS / Linux one-click bootstrap for yt2douyin-skill
# Downloads official douyin-open-cli from ByteDance's official CDN (never bundled)
# and installs Python dependencies.

set -eu

echo "[1/2] Installing official douyin-open-cli..."
tmp_dir="$(mktemp -d)"
trap 'rm -rf "$tmp_dir"' EXIT
curl --fail --location --proto '=https' --proto-redir '=https' \
  'https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/install.sh' \
  --output "$tmp_dir/install.sh"
sh "$tmp_dir/install.sh"

echo "[2/2] Installing Python dependencies..."
script_dir="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
python3 -m pip install -r "$script_dir/../requirements.txt"

echo "Setup complete! Ensure ~/.local/bin is in PATH, then run: douyin-open-cli auth login --begin"
