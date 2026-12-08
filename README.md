# jarvis-setup

A Claude Code skill that makes Claude talk like JARVIS, out loud.

`/speak-jarvis <anything>` rewrites your text the way JARVIS would say it ("Sir, the build has
completed without incident.") and speaks it in a JARVIS voice in near real time: the first sound
comes about a second in.

## Install

Requirements: Python 3.9+ as `python3`, internet access on the first run.

```bash
git clone https://github.com/THOMSETHOM/jarvis-setup.git
mkdir -p ~/.claude/skills && cp -R jarvis-setup/speak-jarvis ~/.claude/skills/
```

Start a new Claude Code session and type:

```
/speak-jarvis good morning
```

The first run sets itself up (about 30 seconds). Everything stays inside the skill folder.
See [speak-jarvis/README.md](speak-jarvis/README.md) for voices, options, platforms and using it
without Claude.

## What else is in this repo

- `speak-jarvis/`: the skill. This is the only part you need.
- `jarvis_say.sh` and `speak.py`: the author's personal macOS `/jarvis` setup. It opens a Terminal
  window that types the words out as they are spoken. It uses fixed paths on the author's machine,
  so you can ignore it.

## License

MIT, see [LICENSE](LICENSE). The voice comes from
[jgkawell/jarvis](https://huggingface.co/jgkawell/jarvis) (MIT) and is played through
[Piper](https://github.com/OHF-Voice/piper1-gpl).
