#!/usr/bin/env python3
"""Speak text out loud in the JARVIS voice, in near real time, then exit.

    python3 speak.py "Good evening, sir. All systems are online."
    python3 speak.py --quality high "Downloads the high-quality voice once, then uses it."
    echo "Text from a pipe" | python3 speak.py -
    python3 speak.py --show --file line.txt     # type the words out as they are spoken

Needs only Python 3.9+. On first run it creates a private virtual environment
next to this file (.venv: piper-tts, onnxruntime, sounddevice; ~200 MB).
The medium JARVIS voice ships in voice/. By default the high-quality voice is
used if it is in voice/ too; it is downloaded (~115 MB, from
huggingface.co/jgkawell/jarvis) only when you run with --quality high.

Uses Piper (small VITS model on onnxruntime). Sentences are synthesized one by
one and pushed to the speaker as soon as each is ready. --show prints each word
to the terminal at (about) the moment it is spoken.
"""
import argparse
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import warnings
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
VENV = HERE / ".venv"
VOICE_DIR = HERE / "voice"
VOICE_URL = "https://huggingface.co/jgkawell/jarvis/resolve/main/en/en_GB/jarvis/{q}/jarvis-{q}.onnx{ext}"
PACKAGES = ["piper-tts", "sounddevice", "numpy"]


def log(msg):
    print(f"[jarvis] {msg}", file=sys.stderr, flush=True)


def venv_python():
    return VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def ensure_env():
    """Re-run this script inside its own venv, creating it on first use."""
    if Path(sys.prefix).resolve() == VENV.resolve():
        return
    if sys.version_info < (3, 9):
        sys.exit("speak.py needs Python 3.9 or newer (found %s)" % sys.version.split()[0])
    py = venv_python()
    if not (VENV / ".ready").exists():
        import venv
        log("First run: installing the voice engine (about a minute)...")
        venv.EnvBuilder(with_pip=True, clear=True).create(VENV)
        subprocess.check_call([str(py), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                               "--upgrade", "pip"])
        subprocess.check_call([str(py), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                               *PACKAGES])
        (VENV / ".ready").touch()
        log("Engine installed.")
    if os.name == "nt":
        sys.exit(subprocess.call([str(py), __file__, *sys.argv[1:]]))
    os.execv(str(py), [str(py), __file__, *sys.argv[1:]])


def ensure_voice(quality):
    """Download the JARVIS Piper voice on first use."""
    model = VOICE_DIR / f"jarvis-{quality}.onnx"
    for path, ext in ((model, ""), (Path(str(model) + ".json"), ".json")):
        if path.exists():
            continue
        VOICE_DIR.mkdir(parents=True, exist_ok=True)
        url = VOICE_URL.format(q=quality, ext=ext)
        log(f"Downloading {path.name} (first run only)...")
        tmp = path.with_suffix(path.suffix + ".part")
        with urllib.request.urlopen(url) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        tmp.replace(path)
    return model


def play_with_cli(audio, sr):
    """Fallback when sounddevice/PortAudio is unavailable."""
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        with wave.open(f, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm)
    for player in (["afplay"], ["paplay"], ["aplay", "-q"], ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]):
        if shutil.which(player[0]):
            subprocess.call(player + [f.name])
            break
    else:
        log(f"No audio player found; speech saved to {f.name}")
        return
    os.unlink(f.name)


ensure_env()

warnings.filterwarnings("ignore")

import numpy as np

try:
    import sounddevice as sd
except (ImportError, OSError):
    sd = None
try:
    from piper_tts import PiperVoice, SynthesisConfig
except ImportError:  # older piper-tts releases
    from piper import PiperVoice, SynthesisConfig


p = argparse.ArgumentParser(description="Speak text in the Jarvis voice.")
p.add_argument("text", nargs="*", help="text to speak, or - to read stdin")
p.add_argument("--file", help="read the text from this file")
p.add_argument("--quality", choices=["auto", "high", "medium"], default="auto",
               help="auto (default): high if it has been downloaded, else the bundled medium voice; "
                    "high: use (and download if needed) the high-quality voice")
p.add_argument("--speed", type=float, default=1.0, help=">1 faster, <1 slower")
p.add_argument("--show", action="store_true", help="type the words out in sync with the speech")
p.add_argument("--timing", action="store_true", help="print latency stats to stderr")
args = p.parse_args()

if args.file:
    text = Path(args.file).read_text(encoding="utf-8")
elif args.text == ["-"]:
    text = sys.stdin.read()
else:
    text = " ".join(args.text)
text = text.strip()
if not text:
    sys.exit(0)

t0 = time.perf_counter()
quality = args.quality
if quality == "auto":
    quality = "high" if (VOICE_DIR / "jarvis-high.onnx").exists() else "medium"
voice = PiperVoice.load(str(ensure_voice(quality)))
cfg = SynthesisConfig(
    length_scale=voice.config.length_scale / args.speed,
    noise_scale=voice.config.noise_scale,
    noise_w_scale=voice.config.noise_w_scale,
)
t_load = time.perf_counter()

# Split into sentences ourselves so we know which words belong to which audio.
paragraphs = [s for s in re.split(r"\n\s*\n", text) if s.strip()]
units = []  # (sentence text, ends_paragraph)
for para in paragraphs:
    sents = [s for s in re.split(r"(?<=[.!?])\s+", " ".join(para.split())) if s]
    for i, s in enumerate(sents):
        units.append((s, i == len(sents) - 1))

# Synthesize in a background thread so the next sentence is ready before the
# current one finishes playing (no gaps between sentences).
q = queue.Queue(maxsize=8)
PAUSE = 0.12      # silence after a sentence (s)
PARA_PAUSE = 0.45  # silence after a paragraph (s)


def producer():
    try:
        for sent, para_end in units:
            parts = [c.audio_float_array.astype(np.float32) for c in voice.synthesize(sent, syn_config=cfg)]
            if not parts:
                continue
            sr = voice.config.sample_rate
            gap = PARA_PAUSE if para_end else PAUSE
            audio = np.concatenate(parts + [np.zeros(int(gap * sr), np.float32)])
            q.put((sr, audio, sent, para_end, gap))
    finally:
        q.put(None)


# --- typewriter display --------------------------------------------------------
show_q = queue.Queue()


def shower():
    width = max(30, min(shutil.get_terminal_size((80, 24)).columns, 90) - 4)
    col = 0
    out = sys.stdout
    while (item := show_q.get()) is not None:
        start, dur, sent, para_end = item
        words = sent.split()
        total = max(1, sum(len(w) + 1 for w in words))
        done = 0
        for w in words:
            wait = start + dur * done / total - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
            if col and col + 1 + len(w) > width:
                out.write("\n  "); col = 0
            elif col:
                out.write(" "); col += 1
            else:
                out.write("  ")
            out.write(w); col += len(w); out.flush()
            done += len(w) + 1
        if para_end:
            wait = start + dur - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
            out.write("\n\n"); col = 0; out.flush()


if args.show:
    sys.stdout.write("\033[2J\033[H\n  \033[1;36mJ.A.R.V.I.S.\033[0m\n\n")
    sys.stdout.flush()
    disp = threading.Thread(target=shower, daemon=True)
    disp.start()

threading.Thread(target=producer, daemon=True).start()
stream = None
first_audio = None
total_samples, sr = 0, 22050
if sd is None:  # no PortAudio: render everything, then play with a command-line player
    chunks = []
    while (item := q.get()) is not None:
        sr, audio = item[0], item[1]
        chunks.append(audio)
    if chunks:
        first_audio = time.perf_counter()
        play_with_cli(np.concatenate(chunks), sr)
        total_samples = sum(len(c) for c in chunks)
    q.put(None)
while (item := q.get()) is not None:
    sr, audio, sent, para_end, gap = item
    if stream is None:
        stream = sd.OutputStream(samplerate=sr, channels=1, dtype="float32")
        stream.start()
        first_audio = time.perf_counter() + stream.latency
    if args.show:
        show_q.put((first_audio + total_samples / sr, len(audio) / sr - gap, sent, para_end))
    stream.write(audio)
    total_samples += len(audio)

if stream is not None:
    stream.stop()  # returns after the buffered audio has finished playing
    stream.close()

if args.show:
    show_q.put(None)
    disp.join()
    sys.stdout.write("\n  \033[2m(finished)\033[0m\n")
    sys.stdout.flush()

if args.timing and first_audio:
    done = time.perf_counter()
    print(f"model load {t_load - t0:.2f}s | first sound after {first_audio - t0:.2f}s | "
          f"{total_samples / sr:.1f}s of speech | total {done - t0:.2f}s", file=sys.stderr)
