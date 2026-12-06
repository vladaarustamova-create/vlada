"""Builds a vertical 1080x1920 reel from the stills in src/.

Edit SHOTS below (order, timing, framing, captions) and re-run:
    python3 make_reel.py            -> reel.mp4
    python3 make_reel.py --preview  -> contact sheet preview.jpg (one frame per shot)
"""
import subprocess, sys, os
from PIL import Image, ImageFilter, ImageDraw, ImageFont, ImageEnhance

W, H, FPS = 1080, 1920, 30
FADE = 0.45  # crossfade between shots, seconds
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"

# box = (center_x, center_y, width, height) in source pixels; start -> end is the slow camera move.
# A box narrower than 9:16 is shown "framed" on a blurred copy of the picture.
SHOTS = [
    dict(src="lobby_empty.jpg", dur=2.6, start=(700, 760, 800, 1422), end=(1850, 760, 800, 1422),
         text="Friday night.\nThe hotel bar."),
    dict(src="she_alone.jpg", dur=2.8, start=(1500, 719, 808, 1438), end=(1490, 690, 620, 1102),
         text="She only came\nto finish her work."),
    dict(src="he_exits_elevator.png", dur=2.6, start=(900, 700, 760, 1350), end=(850, 640, 560, 990),
         text="Then the elevator\nopened."),
    dict(src="him_sheet.jpg", dur=2.0, start=(1330, 560, 560, 990), end=(1330, 470, 440, 780),
         text=""),
    dict(src="he_leans_in.jpg", dur=3.0, start=(1640, 700, 760, 1350), end=(1640, 640, 600, 1065),
         text="“Is this seat taken?”"),
    dict(src="her_faces.jpg", dur=2.2, start=(1667, 718, 460, 460), end=(1667, 712, 400, 400),
         text="Not tonight."),
    dict(src="she_walks_away.jpg", dur=3.0, start=(1390, 720, 810, 1440), end=(1390, 740, 720, 1280),
         text=""),
    dict(src="him_sheet.jpg", dur=2.6, start=(2290, 716, 460, 460), end=(2290, 712, 400, 400),
         text="To be continued…"),
]

_cache = {}
def load(name):
    if name not in _cache:
        _cache[name] = Image.open(os.path.join(HERE, "src", name)).convert("RGB")
    return _cache[name]

def ease(t):
    return t * t * (3 - 2 * t)

def lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))

def render_shot(shot, t):
    """t in 0..1 -> 1080x1920 frame (no text)."""
    img = load(shot["src"])
    cx, cy, bw, bh = lerp(shot["start"], shot["end"], ease(t))
    bw, bh = min(bw, img.width), min(bh, img.height)
    cx = min(max(cx, bw / 2), img.width - bw / 2)
    cy = min(max(cy, bh / 2), img.height - bh / 2)
    # background: cover-crop at 9:16 around the same center, blurred and dimmed
    if bw / bh < W / H - 0.01 or bw / bh > W / H + 0.01:
        ch = min(img.height, max(bh, bw * H / W) * 1.15)
        cw = ch * W / H
        bx0 = min(max(cx - cw / 2, 0), img.width - cw)
        by0 = min(max(cy - ch / 2, 0), img.height - ch)
        bg = img.crop((int(bx0), int(by0), int(bx0 + cw), int(by0 + ch))).resize((W // 4, H // 4))
        bg = bg.filter(ImageFilter.GaussianBlur(10)).resize((W, H), Image.BILINEAR)
        bg = ImageEnhance.Brightness(bg).enhance(0.55)
        fw = W - 120
        fh = int(fw * bh / bw)
        fg = img.resize((fw, fh), Image.LANCZOS, box=(cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2))
        y = (H - fh) // 2 - 80
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rectangle((60 + 10, y + 16, 60 + fw + 10, y + fh + 16), fill=(0, 0, 0, 140))
        bg.paste(shadow.filter(ImageFilter.GaussianBlur(18)), (0, 0), shadow.filter(ImageFilter.GaussianBlur(18)))
        bg.paste(fg, (60, y))
        return bg
    return img.resize((W, H), Image.LANCZOS, box=(cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2))

font = ImageFont.truetype(FONT, 84)
def draw_text(frame, text, alpha):
    if not text or alpha <= 0:
        return frame
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # soft dark band behind the caption
    grad = Image.new("L", (1, 700))
    for i in range(700):
        grad.putpixel((0, i), int(170 * (i / 700) ** 1.6 * alpha))
    band = Image.new("RGBA", (W, 700), (0, 0, 0, 255))
    band.putalpha(grad.resize((W, 700)))
    layer.alpha_composite(band, (0, H - 700))
    box = d.multiline_textbbox((0, 0), text, font=font, spacing=18, align="center")
    tw, th = box[2] - box[0], box[3] - box[1]
    x, y = (W - tw) // 2, H - 420 - th // 2 + int((1 - alpha) * 30)
    for dx, dy in ((3, 3), (2, 2)):
        d.multiline_text((x + dx, y + dy), text, font=font, fill=(0, 0, 0, int(160 * alpha)), spacing=18, align="center")
    d.multiline_text((x, y), text, font=font, fill=(250, 238, 220, int(255 * alpha)), spacing=18, align="center")
    out = frame.convert("RGBA")
    out.alpha_composite(layer)
    return out.convert("RGB")

def frame_at(i, time_in_shot):
    s = SHOTS[i]
    f = render_shot(s, min(time_in_shot / s["dur"], 1))
    a = min(max((time_in_shot - 0.25) / 0.35, 0), 1) * min(max((s["dur"] - time_in_shot) / 0.3, 0), 1)
    return draw_text(f, s["text"], a)

def main():
    if "--preview" in sys.argv:
        thumbs = [frame_at(i, s["dur"] * 0.6).resize((270, 480)) for i, s in enumerate(SHOTS)]
        sheet = Image.new("RGB", (270 * 4 + 50, 480 * 2 + 30), (30, 30, 30))
        for i, th in enumerate(thumbs):
            sheet.paste(th, (10 + (i % 4) * 280, 10 + (i // 4) * 490))
        sheet.save(os.path.join(HERE, "preview.jpg"), quality=90)
        return
    out = os.path.join(HERE, "reel.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p",
                           "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    starts, t = [], 0.0
    for s in SHOTS:
        starts.append(t)
        t += s["dur"] - FADE
    total = t + FADE
    for n in range(int(total * FPS)):
        now = n / FPS
        active = [i for i, st in enumerate(starts) if st <= now < st + SHOTS[i]["dur"]]
        frame = frame_at(active[0], now - starts[active[0]])
        if len(active) > 1:
            j = active[1]
            b = frame_at(j, now - starts[j])
            frame = Image.blend(frame, b, ease(min((now - starts[j]) / FADE, 1)))
        ff.stdin.write(frame.tobytes())
    ff.stdin.close()
    ff.wait()
    print(f"wrote {out} ({total:.1f}s)")

if __name__ == "__main__":
    main()
