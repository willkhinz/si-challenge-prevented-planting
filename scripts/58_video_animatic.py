"""Step 58: docs/video/animatic.mp4, a silent rough cut of the video plan (docs/VIDEO_PLAN.md): the stills from step 56
and the website b-roll from step 57 on the plan's timing, 3:55 in all. For rehearsing and as a base track to record
narration over; the narration and the shots of the presenter are Will's. Run with the system python3:

    python3 scripts/58_video_animatic.py
"""
import pathlib
import shutil
import subprocess

import imageio_ffmpeg

ROOT = pathlib.Path(__file__).resolve().parents[1]
V = ROOT / "docs/video"
TMP = V / "_seg"
FF = imageio_ffmpeg.get_ffmpeg_exe()
PLAN = [("still", "00_title", 15), ("still", "01_problem", 12), ("still", "02_counted_today", 13),
        ("still", "03_nisar", 8), ("broll", "overview", 12), ("still", "04_first_try", 15), ("still", "05_neighbors", 15),
        ("still", "06_dickey", 17), ("still", "07_model", 18), ("still", "08_county_check", 20), ("still", "09_result", 20),
        ("still", "10_scale_97", 15), ("still", "11_flood_2019", 15), ("still", "12_safety", 25), ("still", "13_next", 15)]
ENC = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30", "-crf", "20", "-vf", "scale=1920:1080,setsar=1"]

shutil.rmtree(TMP, ignore_errors=True)
TMP.mkdir()
segs = []
for i, (kind, name, sec) in enumerate(PLAN):
    seg = TMP / f"{i:02d}.mp4"
    src = ["-loop", "1", "-i", str(V / "stills" / f"{name}.png")] if kind == "still" else ["-i", str(V / "broll" / f"{name}.mp4")]
    subprocess.run([FF, "-y", "-loglevel", "error", *src, "-t", str(sec), *ENC, str(seg)], check=True)
    segs.append(seg)
(TMP / "list.txt").write_text("".join(f"file '{s.name}'\n" for s in segs))
out = V / "animatic.mp4"
subprocess.run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(TMP / "list.txt"), "-c", "copy",
                "-movflags", "+faststart", str(out)], check=True)
shutil.rmtree(TMP)
print("wrote", out.name, f"{sum(s for *_, s in PLAN)} s, {out.stat().st_size / 1e6:.1f} MB")
