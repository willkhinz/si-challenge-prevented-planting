"""Step 57: screen-recorded b-roll of the project website for the video (1920x1080 MP4s in docs/video/broll/).
Opens the published site in Chrome through Playwright, lets each page's opening play, then scrolls slowly.
The site itself is not changed. Run with the system python3 (it has Playwright), not the project .venv:

    python3 scripts/57_video_broll.py            # or SITE=http://127.0.0.1:8780/ for a local copy
"""
import os
import pathlib
import shutil
import subprocess
import time

import imageio_ffmpeg

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/video/broll"
TMP = OUT / "_raw"
FFMPEG_NOTE = "imageio-ffmpeg's own ffmpeg (Homebrew's was broken on Dec 10: missing libx265)"
SITE = os.environ.get("SITE", "https://unsown.hinzwilliam52.workers.dev/")
CLIPS = [  # (name, page, seconds to wait at the top, scroll steps, pixels per step)
    ("overview", "index.html", 9, 60, 120),
    ("model", "model.html", 3, 70, 110),
    ("results", "results.html", 3, 70, 110),
    ("beyond", "beyond.html", 3, 60, 110),
]

OUT.mkdir(parents=True, exist_ok=True)
FPS = 15


def grab(page, frames):
    f = TMP / f"f{len(frames):05d}.jpg"
    page.screenshot(path=str(f), type="jpeg", quality=92)
    frames.append(f)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")   # the installed Google Chrome, as tools/sitecheck does
    for name, page_name, wait, steps, px in CLIPS:
        shutil.rmtree(TMP, ignore_errors=True)
        TMP.mkdir(parents=True)
        page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        page.goto(SITE + page_name, wait_until="networkidle")
        frames = []
        t_end = time.time() + wait                       # the page's opening, captured as it plays
        while time.time() < t_end:
            t0 = time.time(); grab(page, frames); time.sleep(max(0, 1 / FPS - (time.time() - t0)))
        page.mouse.move(960, 540)
        for _ in range(steps):                           # a slow scroll, three frames per wheel step
            page.mouse.wheel(0, px)
            for _ in range(3):
                t0 = time.time(); grab(page, frames); time.sleep(max(0, 1 / FPS - (time.time() - t0)))
        for _ in range(FPS * 2):
            grab(page, frames)
        page.close()
        mp4 = OUT / f"{name}.mp4"
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(TMP / "f%05d.jpg"),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-r", "30", "-movflags", "+faststart",
                        str(mp4)], check=True)
        print("wrote", mp4.name, f"{len(frames)} frames, {mp4.stat().st_size / 1e6:.1f} MB")
    browser.close()
shutil.rmtree(TMP, ignore_errors=True)
