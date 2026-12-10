"""Build the Astral Age pilot: score -> frames -> video.mp4 -> keyframes.jpg.

    python studio/build.py            # full build at the repository root
    python studio/build.py --preview  # only the 8 sampled stills, as PNGs in build/preview

Needs Python 3 with numpy and Pillow, ffmpeg/ffprobe on PATH and bash (for keyframes.sh).
"""
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import render  # noqa: E402
import score   # noqa: E402

BUILD = os.path.join(ROOT, "build")


def preview():
    out = os.path.join(BUILD, "preview")
    os.makedirs(out, exist_ok=True)
    picks = {int(round((i + 0.5) * render.DUR / 8 * render.FPS)): i for i in range(8)}
    tiles = []
    for n, frame in render.frames(only=set(picks)):
        path = os.path.join(out, f"still-{picks[n]}.png")
        Image.fromarray(frame).save(path)
        tiles.append((picks[n], Image.fromarray(frame)))
        print("preview", path, flush=True)
    tiles.sort()
    sheet = Image.new("RGB", (4 * 248 + 12, 2 * 441 + 4), "black")
    for i, im in tiles:
        im.thumbnail((248, 441), Image.LANCZOS)
        sheet.paste(im, ((i % 4) * 252, (i // 4) * 445))
    sheet.save(os.path.join(out, "sheet-preview.jpg"), quality=92)


def build():
    os.makedirs(BUILD, exist_ok=True)
    wav = os.path.join(BUILD, "score.wav")
    t0 = time.time()
    score.write_wav(wav, score.compose())
    print(f"score: {wav} ({time.time() - t0:.0f}s)", flush=True)

    video = os.path.join(ROOT, "video.mp4")
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{render.W}x{render.H}", "-r", str(render.FPS), "-i", "-",
        "-i", wav,
        "-map", "0:v", "-map", "1:a",
        "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-maxrate", "14M", "-bufsize", "28M",
        "-profile:v", "high", "-level", "4.2",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
        "-movflags", "+faststart", "-t", f"{render.DUR:.3f}",
        video,
    ]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    for n, data in render.parallel_frames(workers=6):
        enc.stdin.write(data)
        if n % 60 == 0:
            print(f"frame {n}/{render.TOTAL}  {time.time() - t0:.0f}s", flush=True)
    enc.stdin.close()
    if enc.wait() != 0:
        raise SystemExit("ffmpeg failed")
    print(f"video: {video} ({os.path.getsize(video) / 2**20:.1f} MiB, {time.time() - t0:.0f}s)", flush=True)

    subprocess.run(["bash", os.path.join(HERE, "keyframes.sh")], cwd=ROOT, check=True)
    print("sheet:", os.path.join(ROOT, "keyframes.jpg"), os.path.getsize(os.path.join(ROOT, "keyframes.jpg")), "bytes")


if __name__ == "__main__":
    preview() if "--preview" in sys.argv else build()
