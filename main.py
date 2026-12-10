"""Entry program for the Astral Age Sprint bounty (program/v1).

Copies the keyframes sheet of the entry video to /output/entry.png and
prints that path. Standard library only.

The video itself (video.mp4, 60 s vertical 1080x1920) was made before
entering by build.py + synth_audio.py in this repository; keyframes.jpg
is the sheet of its 8 stills, made from video.mp4 with the exact ffmpeg
commands in the bounty rules.
"""
import os
import shutil


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "entry.png")
    shutil.copyfile(os.path.join(here, "keyframes.jpg"), out)
    print(out)


if __name__ == "__main__":
    main()
