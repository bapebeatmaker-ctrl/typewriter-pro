import os
import random
import tempfile
import subprocess
from PIL import Image, ImageDraw, ImageFont
import soundfile as sf
import imageio_ffmpeg
from kbd_sound import build_synced_audio

BADGE_STYLES = [
    "Без плашки (Прозрачный фон)",
    "Прямоугольник (Чёткий)",
    "Скруглённый прямоугольник",
    "Вытянутый овал (Капсула)",
    "Кибер-скос (Срезанные углы)",
    "Построчная лента (За текстом)",
    "Вырезки из газет (Ransom Note)",
]

PAPER_PALETTES = [
    ((242, 236, 222), (20, 20, 22)),
    ((220, 38, 38), (255, 255, 255)),
    ((250, 204, 21), (18, 18, 20)),
    ((24, 24, 27), (245, 245, 245)),
    ((37, 99, 235), (255, 255, 255)),
    ((234, 226, 208), (185, 28, 28)),
]

def build_typing_timeline(text, speed_pct, humanize=True):
    if not text:
        text = "ПРИВЕТ! TYPEWRITER PRO"
    base_delay = 0.24 - (speed_pct / 100.0) * 0.215
    rng = random.Random(101)
    events = []
    t = 0.15
    for ch in text:
        events.append((t, ch))
        step = base_delay * (rng.uniform(0.65, 1.45) if humanize else 1.0)
        if ch in ".,!?;:":
            step += base_delay * 2.2
        elif ch == "\n":
            step += base_delay * 2.8
        t += max(0.018, step)
    return events, t + 1.4

def _render_ransom_note(canvas, W, H, lines, font_path, font_size, badge_alpha):
    rng = random.Random(777)
    fonts_dir = os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts")
    pool = [os.path.join(fonts_dir, f) for f in ["arialbd.ttf", "impact.ttf", "georgiaz.ttf", "timesbd.ttf", "comicbd.ttf", "trebucbd.ttf"] if os.path.exists(os.path.join(fonts_dir, f))]
    if not pool:
        pool = [font_path]

    sz = max(24, font_size * 2)
    step_y = int(sz * 1.45)
    cur_y = (H - len(lines) * step_y) // 2

    for ln in lines:
        char_boxes = []
        for idx, ch in enumerate(ln):
            if ch == " ":
                char_boxes.append((None, int(sz * 0.45)))
                continue
            fp = rng.choice(pool)
            try:
                f = ImageFont.truetype(fp, int(sz * rng.uniform(0.92, 1.15)))
            except Exception:
                f = ImageFont.load_default()
            bg_c, fg_c = rng.choice(PAPER_PALETTES)
            pad_x, pad_y = int(sz * 0.22), int(sz * 0.16)
            bw = int(sz * 0.85) + pad_x * 2
            bh = int(sz * 1.15) + pad_y * 2
            tile = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
            td = ImageDraw.Draw(tile, "RGBA")
            poly = [
                (rng.randint(0, 6), rng.randint(0, 6)),
                (bw - rng.randint(1, 6), rng.randint(0, 6)),
                (bw - rng.randint(1, 6), bh - rng.randint(1, 6)),
                (rng.randint(0, 6), bh - rng.randint(1, 6)),
            ]
            td.polygon(poly, fill=(*bg_c, int(badge_alpha * 2.55)), outline=(0, 0, 0, 90))
            bb = td.textbbox((0, 0), ch, font=f)
            tx = (bw - (bb[2] - bb[0])) // 2 - bb[0]
            ty = (bh - (bb[3] - bb[1])) // 2 - bb[1]
            td.text((tx, ty), ch, font=f, fill=(*fg_c, 255))
            rot = tile.rotate(rng.uniform(-9.5, 9.5), expand=True, resample=Image.Resampling.BICUBIC)
            char_boxes.append((rot, rot.width + int(sz * 0.06)))

        row_w = sum(w_i for _, w_i in char_boxes)
        cur_x = (W - row_w) // 2
        for tile_im, adv in char_boxes:
            if tile_im is not None:
                jy = rng.randint(-int(sz * 0.08), int(sz * 0.08))
                canvas.alpha_composite(tile_im, (cur_x, cur_y + jy))
            cur_x += adv
        cur_y += step_y

def render_frame_2x(w, h, visible_text, cursor_on, font_path, font_size, text_col, badge_idx, badge_col, badge_alpha, stroke_w):
    W, H = w * 2, h * 2
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    disp = visible_text + ("|" if cursor_on else "")
    lines = disp.split("\n") if disp else [""]

    if badge_idx == 6:
        _render_ransom_note(canvas, W, H, lines, font_path, font_size, badge_alpha)
        return canvas.resize((w, h), Image.Resampling.LANCZOS)

    draw = ImageDraw.Draw(canvas, "RGBA")
    try:
        font = ImageFont.truetype(font_path, max(16, font_size * 2))
    except Exception:
        font = ImageFont.load_default()

    line_heights, line_widths = [], []
    for ln in lines:
        bbox = draw.textbbox((0, 0), ln if ln else " ", font=font)
        line_widths.append(bbox[2] - bbox[0])
        line_heights.append(int((bbox[3] - bbox[1]) * 1.28))

    max_w = max(line_widths) if line_widths else 40
    tot_h = sum(line_heights) if line_heights else 40
    pad_x, pad_y = int(font_size * 0.9), int(font_size * 0.55)
    bx0, by0 = (W - max_w) // 2 - pad_x, (H - tot_h) // 2 - pad_y
    bx1, by1 = (W + max_w) // 2 + pad_x, (H + tot_h) // 2 + pad_y
    b_rgba = (*badge_col, int(badge_alpha * 2.55))

    if badge_idx == 1:
        draw.rectangle([bx0, by0, bx1, by1], fill=b_rgba)
    elif badge_idx == 2:
        draw.rounded_rectangle([bx0, by0, bx1, by1], radius=int(font_size * 0.65), fill=b_rgba)
    elif badge_idx == 3:
        draw.rounded_rectangle([bx0, by0, bx1, by1], radius=(by1 - by0) // 2, fill=b_rgba)
    elif badge_idx == 4:
        cut = int(font_size * 0.7)
        draw.polygon([(bx0 + cut, by0), (bx1, by0), (bx1, by1 - cut), (bx1 - cut, by1), (bx0, by1), (bx0, by0 + cut)], fill=b_rgba)

    cur_y = (H - tot_h) // 2
    for idx, ln in enumerate(lines):
        lw, lh = line_widths[idx], line_heights[idx]
        lx = (W - lw) // 2
        if badge_idx == 5 and ln.strip():
            draw.rounded_rectangle([lx - pad_x // 2, cur_y - 4, lx + lw + pad_x // 2, cur_y + lh - 4], radius=12, fill=b_rgba)
        draw.text((lx, cur_y), ln, font=font, fill=(*text_col, 255), stroke_width=stroke_w * 2, stroke_fill=(0, 0, 0, 255))
        cur_y += lh

    return canvas.resize((w, h), Image.Resampling.LANCZOS)

def export_transparent_video(out_path, w, h, text, cfg):
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    events, total_dur = build_typing_timeline(text, cfg["speed"], cfg["humanize"])
    audio = build_synced_audio(events, total_dur, cfg["sound_idx"], cfg["custom_wav"], sr=48000)

    tmp_dir = tempfile.mkdtemp()
    wav_path = os.path.join(tmp_dir, "sound.wav")
    sf.write(wav_path, audio, 48000, subtype="PCM_24")

    fps = 30
    total_frames = int(total_dur * fps)
    for f_idx in range(total_frames):
        t_now = f_idx / fps
        typed_count = sum(1 for ev_t, _ in events if ev_t <= t_now)
        im = render_frame_2x(w, h, text[:typed_count], (int(t_now * 2.5) % 2 == 0), cfg["font_path"], cfg["font_size"],
                             cfg["text_col"], cfg["badge_idx"], cfg["badge_col"], cfg["badge_alpha"], cfg["stroke"])
        im.save(os.path.join(tmp_dir, f"f_{f_idx:05d}.png"), "PNG")

    if out_path.lower().endswith(".webm"):
        cmd = [ffmpeg, "-y", "-framerate", str(fps), "-i", os.path.join(tmp_dir, "f_%05d.png"),
               "-i", wav_path, "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "4M", "-c:a", "libopus", out_path]
    else:
        cmd = [ffmpeg, "-y", "-framerate", str(fps), "-i", os.path.join(tmp_dir, "f_%05d.png"),
               "-i", wav_path, "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-c:a", "pcm_s24le", out_path]

    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
