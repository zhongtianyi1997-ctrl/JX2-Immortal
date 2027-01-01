#!/bin/sh
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v node >/dev/null 2>&1; then
  echo "Install Node.js 24.10 or later from nodejs.org and try again."
  read -r reply
  exit 1
fi
node server/desktop.js --public || { echo "Press Return to close."; read -r reply; exit 1; }
