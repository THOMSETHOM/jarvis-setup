---
name: speak-jarvis
description: Speak text out loud in the JARVIS voice. Rewrites the given text as something JARVIS would say (formal, dry British butler-AI, addressing the user as "sir") and plays it through the speakers in near real time. Use when the user invokes /speak-jarvis or asks Jarvis to say, announce or read something aloud.
argument-hint: <what Jarvis should say>
allowed-tools: Bash(python3:*)
---

# Speak as JARVIS

Input: $ARGUMENTS

## 1. Rewrite the input as a JARVIS line

Turn the input into what JARVIS (Tony Stark's AI butler) would say. Keep the meaning and every fact
(numbers, names, times), but change the delivery:

- Address the user as **"sir"**: usually "Sir," at the start or ", sir." at the end, not both.
- Formal, calm, precise British English, with a light dry wit when it fits. Never goofy.
- Butler phrasing where it fits: "Might I suggest…", "I've taken the liberty of…",
  "As you wish.", "Shall I…?", "Very good, sir.", "All systems are…".
- Keep it short: 1–3 sentences, unless the input itself is long.
- Plain spoken text only: no emoji, markdown, URLs, code or symbols. Write things out as they
  are spoken: "three forty-five p.m." not "15:45", "percent" not "%".
- If the input is already a finished JARVIS line, use it as is.

Examples:
- "build finished" → "Sir, the build has completed without incident."
- "3 new emails, one from mom" → "You have three new messages, sir. One of them is from your mother."
- "good morning" → "Good morning, sir. All systems are online and ready."
- "battery at 15%" → "Sir, battery power is down to fifteen percent. Might I suggest a charger?"

## 2. Speak it

`speak.py` sits in this skill's own folder (its base directory). Run it with the Bash tool, with
`${CLAUDE_SKILL_DIR}` replaced by that folder's absolute path if it was not filled in, and the
JARVIS line between the `JARVIS_LINE` markers. Do not pass `--quality`: the script uses the
high-quality voice if it has been downloaded, and otherwise the medium voice bundled with the skill.
Reading the text from stdin through a quoted heredoc keeps apostrophes and quotes safe. Give the
command a timeout of 600000 ms: the very first run installs the voice engine (about 30 seconds,
needs internet), and every later run starts speaking in about a second.

```bash
python3 "${CLAUDE_SKILL_DIR}/speak.py" - <<'JARVIS_LINE'
Good evening, sir. All systems are online.
JARVIS_LINE
```

The command returns once the speech has finished playing. On success it prints nothing, except
`[jarvis] …` setup notes on the first run.

If it fails:
- `python3: command not found` or "needs Python 3.9 or newer": tell the user to install Python 3.9+
  (macOS: `xcode-select --install` or python.org; Linux: their package manager).
- A pip or download error on the first run: check the internet connection, delete the skill's
  `.venv` folder, and run again.
- Linux with no sound: install PortAudio (`sudo apt install libportaudio2`), or make sure one of
  `paplay`, `aplay` or `ffplay` exists.

Only if the user asks for the better voice, run the same command once with `--quality high`
added: that downloads the high-quality voice (about 115 MB) and every later run uses it.

## 3. Reply

Reply with just the line that was spoken, in quotes. If the command failed, show the error and the fix.
