#!/bin/bash
printf '\033]0;JARVIS\007'
"/Users/thomsethom/Downloads/jarvis-setup/.venv/bin/python" "/Users/thomsethom/Downloads/jarvis-setup/speak.py" --quality high --show --file "/Users/thomsethom/Downloads/jarvis-setup/run/line.txt"
# Close this window once speech is done: a detached helper waits for the shell to exit
# (so Terminal doesn't ask "terminate processes?") and closes the window on this tty.
T=$(tty)
nohup osascript -e 'on run argv' -e 'delay 1' -e 'tell application "Terminal"' \
  -e 'repeat with w in windows' -e 'repeat with t in tabs of w' \
  -e 'if tty of t is (item 1 of argv) then' -e 'close w' -e 'return' -e 'end if' \
  -e 'end repeat' -e 'end repeat' -e 'end tell' -e 'end run' "$T" >/dev/null 2>&1 &
disown
exit 0
