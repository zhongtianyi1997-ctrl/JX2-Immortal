#!/bin/sh
cd "$(dirname "$0")" || exit 1
export PATH="/Library/Frameworks/Python.framework/Versions/Current/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v python3 >/dev/null; then
  echo "Python 3.11 or newer is required."
  read -r answer
  exit 1
fi
python3 -B desktop/manager.py
status=$?
if [ "$status" -ne 0 ]; then
  echo "Press Return to close."
  read -r answer
fi
exit "$status"
