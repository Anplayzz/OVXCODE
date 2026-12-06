#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

APP_NAME="OVXCODE"
SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PREFIX="${PREFIX:-/data/data/com.termux/files/usr}"
DATA_HOME="${HOME}/.local/share/ovxcode"
APP_HOME="${DATA_HOME}/app"
VENV="${DATA_HOME}/venv"
BIN_HOME="${HOME}/.local/bin"

if [[ ! -d "$SOURCE_DIR/ovxcode" || ! -f "$SOURCE_DIR/requirements.txt" ]]; then
  echo "Run this script from the extracted OVXCODE 3.2.0 folder."
  exit 1
fi

if ! command -v pkg >/dev/null 2>&1; then
  echo "This installer is intended for Termux."
  exit 1
fi

printf '\n  OVXCODE 3.2.0 · Termux installer\n\n'
printf '[1/5] Installing system requirements...\n'
pkg install -y python git

printf '[2/5] Preparing application directory...\n'
mkdir -p "$DATA_HOME" "$BIN_HOME"
rm -rf "$APP_HOME.new"
mkdir -p "$APP_HOME.new"
cp -R "$SOURCE_DIR/ovxcode" "$APP_HOME.new/"
cp "$SOURCE_DIR/run.py" "$SOURCE_DIR/requirements.txt" "$APP_HOME.new/"
rm -rf "$APP_HOME"
mv "$APP_HOME.new" "$APP_HOME"

printf '[3/5] Preparing isolated Python environment...\n'
if [[ ! -x "$VENV/bin/python" ]]; then
  python -m venv "$VENV"
fi
"$VENV/bin/python" -m pip install --upgrade pip
"$VENV/bin/python" -m pip install -r "$APP_HOME/requirements.txt"

printf '[4/5] Installing the ovx launcher...\n'
cat > "$BIN_HOME/ovx" <<EOF
#!$PREFIX/bin/bash
export PYTHONPATH="$APP_HOME\${PYTHONPATH:+:\$PYTHONPATH}"
exec "$VENV/bin/python" "$APP_HOME/run.py" "\$@"
EOF
chmod +x "$BIN_HOME/ovx"

printf '[5/5] Configuring PATH...\n'
for rc in "$HOME/.bashrc" "$HOME/.zshrc"; do
  if [[ -f "$rc" ]] && ! grep -Fq 'export PATH="$HOME/.local/bin:$PATH"' "$rc"; then
    printf '\n# OVXCODE launcher\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$rc"
  fi
done
export PATH="$BIN_HOME:$PATH"

printf '\nOVXCODE 3.2.0 installed. Existing ~/.ovxcode data was not changed.\n'
printf 'Start now with: ovx\n'
printf 'If the command is not found in a new session, run: source ~/.bashrc\n\n'
