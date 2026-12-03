"""Feature shorts (9:16) cut from the GRAZR DP-501 film, plus a Reels / Shorts cover for each.

  python3 video501/shorts.py --frames video501/frames_v --film video501/out/GRAZR_DP-501_film_9x16.mp4 --out video501/out/shorts_v

Each clip is one or two shots of the film (cut on the music's phrase starts, the copy as in the film)
followed by the logo end card on the song's closing bars. Picture comes from the rendered PNG frames;
sound is cut from the finished film.
"""
import argparse
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compose as C  # noqa: E402

FPS = C.FPS
P = [b - C.M_A0 for b in (0.441, 7.802, 15.302, 22.976, 30.674, 38.383)]   # phrase starts (= scene.P)
SPLICE = C.M_A1 - C.M_A0          # film time of the jump onto the song's ending
W, H = 1080, 1920
TAIL = 3.6                        # logo end card
F_KR_B = os.path.join(HERE, "fonts", "Pretendard-Regular.otf")
F_EN_M = os.path.join(HERE, "fonts", "Montserrat_500Medium.ttf")

# (file, start, end, cover frame, cover headline, cover sub line); times are film seconds
CLIPS = [
    ("01_carbon_face_limited", P[1], P[2], 300, "풀 카본 페이스\n300개 한정판", "FULL CARBON FACE · LIMITED TO 300"),
    ("02_rear_brass_weight", P[2], P[3], 470, "후면 황동추\n낮고 깊은 무게중심", "REAR BRASS WEIGHT"),
    ("03_brass_sole", P[3], P[4], 690, "금빛 각인 황동 바닥", "GOLD-ENGRAVED BRASS SOLE"),
    ("04_aiming_line", P[4], P[5], 790, "샤프트까지 이어진 조준 라인", "MAPLE AIMING LINE"),
    ("05_stroke", P[5], SPLICE, 1000, "더 쉽게, 더 정교하게", "EASIER, MORE PRECISE"),
]


def frame(frames, ov, n):
    img = np.asarray(Image.open(C.frame_path(frames, n)).convert("RGB"), np.float32) / 255.0
    img = img.copy()
    ov.text(img, n / FPS)
    return img


def make_clip(a, ov, dither, name, t0, t1):
    f0, f1 = int(round(t0 * FPS)), int(round(t1 * FPS))
    n_body, n_tail = f1 - f0, int(round(TAIL * FPS))
    dur = (n_body + n_tail) / FPS
    body = n_body / FPS
    out = os.path.join(a.out, name + ".mp4")
    af = (f"[1:a]atrim={t0:.3f}:{t0 + body - 0.031:.3f},asetpts=PTS-STARTPTS[b];"
          f"[1:a]atrim={SPLICE:.3f}:{SPLICE + TAIL + 0.1:.3f},asetpts=PTS-STARTPTS[l];"
          f"[b][l]acrossfade=d=0.012:c1=tri:c2=tri,"
          f"afade=t=in:d=0.25,afade=t=out:st={dur - 0.9:.3f}:d=0.9,atrim=end={dur:.3f}[aout]")
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", a.film, "-filter_complex", af, "-map", "0:v", "-map", "[aout]",
           "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", "-c:a", "aac", "-b:a", "320k", "-t", f"{dur:.3f}", out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n_body + n_tail):
        if i < n_body:
            img = frame(a.frames, ov, f0 + i)
        else:
            img = np.zeros((H, W, 3), np.float32)
            ov.logo(img, C.T_LOGO + (i - n_body) / FPS)
        t = i / FPS
        img *= C.ease(t / 0.15) * (1.0 - C.ease((t - (dur - 0.8)) / 0.8))
        img += dither[i % len(dither)]
        ff.stdin.write((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
    ff.stdin.close()
    ff.wait()
    print(f"{out}  {dur:.2f}s")


def make_cover(a, name, n, head, sub):
    """Reels / Shorts cover: text inside the centre 3:4 the profile grid shows."""
    img = np.asarray(Image.open(C.frame_path(a.frames, n)).convert("RGB"), np.float32) / 255.0
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    img = img * (1.0 - 0.8 * np.exp(-((yy - 0.72) / 0.12) ** 2))
    im = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))
    d = ImageDraw.Draw(im)
    f_kr = ImageFont.truetype(F_KR_B, 84)
    f_en = ImageFont.truetype(F_EN_M, 30)
    f_br = ImageFont.truetype(F_EN_M, 30)
    lines = [l for part in head.split("\n") for l in C.wrap(part, f_kr, 0, int(W * 0.80))]
    y = int(H * 0.68)
    sub_m = C.tracked(sub, f_en, 8)
    if sub_m.width > W * 0.86:
        sub_m = sub_m.resize((int(W * 0.86), int(sub_m.height * W * 0.86 / sub_m.width)), Image.LANCZOS)
    im.paste((222, 190, 120), ((W - sub_m.width) // 2, y - 58), sub_m)
    for line in lines:
        w = d.textlength(line, font=f_kr)
        d.text(((W - w) / 2, y), line, font=f_kr, fill=(245, 245, 245))
        y += 108
    br = C.tracked("GRAZR DP-501", f_br, 8)
    im.paste((210, 210, 210), ((W - br.width) // 2, int(H * 0.16)), br)
    p = os.path.join(a.out, name + "_cover.jpg")
    im.save(p, quality=92)
    print(p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--film", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default="", help="comma list of clip numbers, e.g. 1,3")
    ap.add_argument("--covers-only", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ov = C.Overlay(W, H)
    rng = np.random.default_rng(501)
    dither = [(rng.random((H, W, 1), np.float32) - 0.5) * (1.2 / 255) for _ in range(8)]
    only = {int(x) for x in a.only.split(",") if x}
    for i, (name, t0, t1, tn, head, sub) in enumerate(CLIPS, 1):
        if only and i not in only:
            continue
        make_cover(a, name, tn, head, sub)
        if not a.covers_only:
            make_clip(a, ov, dither, name, t0, t1)


if __name__ == "__main__":
    main()
