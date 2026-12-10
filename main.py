"""make.fun entrypoint: hand in the sheet of 8 stills of video.mp4.

The video itself is made beforehand by studio/build.py (see README.md);
the grader's sandbox only needs this copy, standard library only.
"""
import os
import shutil

here = os.path.dirname(os.path.abspath(__file__))
out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
os.makedirs(out_dir, exist_ok=True)
out = os.path.join(out_dir, "entry.png")
shutil.copyfile(os.path.join(here, "keyframes.jpg"), out)
os.chmod(out, 0o644)
print(out)
