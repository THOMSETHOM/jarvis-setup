# speak-jarvis

A Claude Code skill. `/speak-jarvis <anything>` rewrites your text as something JARVIS would say
("Sir, the build has completed without incident.") and speaks it out loud in a JARVIS voice, in
near real time (the first sound comes about a second in).

## Install

1. Copy this `speak-jarvis` folder into your Claude skills folder:
   - for every project: `~/.claude/skills/speak-jarvis/`
   - for one project only: `<project>/.claude/skills/speak-jarvis/`

   ```bash
   mkdir -p ~/.claude/skills && cp -R speak-jarvis ~/.claude/skills/
   ```
2. Start a new Claude Code session and type `/speak-jarvis good morning`.

That is all. You need Python 3.9 or newer as `python3` and internet access the first time. The
first run takes about 30 seconds: it creates a private `.venv` inside the skill folder
(piper-tts, onnxruntime, sounddevice; about 200 MB). Nothing is installed system-wide.

## Voices

The medium JARVIS voice (64 MB) ships in `voice/`. A better, high-quality voice (114 MB) is
too big for GitHub, so it is downloaded on request:

```bash
python3 ~/.claude/skills/speak-jarvis/speak.py --quality high "Upgrading my voice, sir."
```

After that the skill always uses the high-quality voice; until then it uses the medium one.

## Use it without Claude

```bash
python3 ~/.claude/skills/speak-jarvis/speak.py "Good evening, sir."
python3 ~/.claude/skills/speak-jarvis/speak.py --show "Types the words as they are spoken."
```

Options: `--quality auto|high|medium` (auto, the default, picks high when it has been downloaded), `--speed 1.1`,
`--show`, `--timing`, `-` to read the text from stdin, `--file path.txt`.

## Platforms

- macOS: works out of the box.
- Linux: needs PortAudio for streaming playback (`sudo apt install libportaudio2`). Without it the
  script falls back to `paplay`, `aplay` or `ffplay`.
- Windows: should work with `python` in place of `python3`, but has not been tested.

## Uninstall

Delete the `speak-jarvis` folder. Its `.venv` and `voice` folders live inside it.

## Credits

The voice is `jgkawell/jarvis` on Hugging Face (MIT license), played through Piper TTS.
