#!/bin/bash
# Usage: jarvis_say.sh <<'JARVIS_LINE' ... JARVIS_LINE
# Reads the JARVIS text from stdin, opens a new Terminal window that speaks it and
# types the words out as they are spoken. Returns at once; the window stays open
# until the user closes it.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
RUN="$HERE/run"
mkdir -p "$RUN"
cat > "$RUN/line.txt"
[ -s "$RUN/line.txt" ] || { echo "jarvis_say: no text on stdin" >&2; exit 1; }
cat > "$RUN/jarvis.command" <<EOF
#!/bin/bash
printf '\033]0;JARVIS\007'
"$HERE/.venv/bin/python" "$HERE/speak.py" --quality high --show --file "$RUN/line.txt"
# Close this window once speech is done: a detached helper waits for the shell to exit
# (so Terminal doesn't ask "terminate processes?") and closes the window on this tty.
T=\$(tty)
nohup osascript -e 'on run argv' -e 'delay 1' -e 'tell application "Terminal"' \\
  -e 'repeat with w in windows' -e 'repeat with t in tabs of w' \\
  -e 'if tty of t is (item 1 of argv) then' -e 'close w' -e 'return' -e 'end if' \\
  -e 'end repeat' -e 'end repeat' -e 'end tell' -e 'end run' "\$T" >/dev/null 2>&1 &
disown
exit 0
EOF
chmod +x "$RUN/jarvis.command"
open -a Terminal "$RUN/jarvis.command"
echo "JARVIS window opened."
