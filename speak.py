"""Speak the given text in the Jarvis voice, in near real time, then exit.

    .venv/bin/python speak.py "Good evening, sir. All systems are online."
    .venv/bin/python speak.py --quality medium "Faster, slightly rougher voice."
    echo "Text from a pipe" | .venv/bin/python speak.py -
    .venv/bin/python speak.py --show --file line.txt     # type the words out as they are spoken

Uses Piper (small VITS model on onnxruntime). Sentences are synthesized one by
one and pushed to the speaker as soon as each is ready, so playback starts after
the first sentence instead of after the whole text. --show prints each word to the
terminal at (about) the moment it is spoken (timing = share of characters within
each sentence's audio).
"""
import argparse
import queue
import re
import shutil
import threading
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

import numpy as np
import sounddevice as sd
from piper_tts import PiperVoice, SynthesisConfig

HERE = Path(__file__).resolve().parent

p = argparse.ArgumentParser(description="Speak text in the Jarvis voice.")
p.add_argument("text", nargs="*", help="text to speak, or - to read stdin")
p.add_argument("--file", help="read the text from this file")
p.add_argument("--quality", choices=["high", "medium"], default="high")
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
voice = PiperVoice.load(str(HERE / "speak-jarvis" / "voice" / f"jarvis-{args.quality}.onnx"))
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
