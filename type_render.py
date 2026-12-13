import os
import sys
import random
import shutil
import tempfile
import subprocess
from functools import lru_cache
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

MAGAZINE_CUTOUTS = [
    ((228, 30, 99), (255, 255, 255), (20, 20, 22)),
    ((245, 240, 228), (22, 22, 24), None),
    ((37, 99, 235), (255, 255, 255), (15, 23, 42)),
    ((250, 204, 21), (20, 20, 22), (255, 255, 255)),
    ((101, 163, 13), (255, 255, 255), (20, 35, 10)),
    ((234, 88, 12), (255, 255, 255), (30, 15, 5)),
    ((24, 24, 27), (255, 255, 255), None),
    ((216, 180, 254), (24, 24, 27), (255, 255, 255)),
    ((220, 38, 38), (250, 204, 21), (20, 20, 20)),
    ((203, 213, 225), (15, 23, 42), None),
    ((13, 148, 136), (255, 255, 255), (10, 30, 28)),
    ((147, 51, 234), (250, 204, 21), (20, 10, 30)),
]

def build_typing_timeline(text, speed_pct, humanize=True):
    if not text:
        return [], 0.0
    base_delay = 0.24 - (speed_pct / 100.0) * 0.215
    rng = random.Random()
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

@lru_cache(maxsize=4)
def _get_font_pool(fallback_path):
    pool = []
    try:
        from font_engine import scan_ransom_fonts
        pool = list(scan_ransom_fonts())
    except Exception:
        pool = []
    if not pool:
        try:
            from font_engine import scan_bilingual_fonts
            pool = [e["path"] for e in scan_bilingual_fonts()]
        except Exception:
            pool = []
    return pool if pool else [fallback_path]

def _render_ransom_note(canvas, W, H, lines, font_path, font_size, badge_alpha, seed=888):
    rng = random.Random(seed)
    pool = _get_font_pool(font_path)
    sz = max(26, font_size * 2)
    step_y = int(sz * 1.42)
    cur_y = (H - len(lines) * step_y) // 2
    for ln in lines:
        char_boxes = []
        for ch in ln:
            if ch == " ":
                char_boxes.append((None, int(sz * 0.42)))
                continue
            fp = rng.choice(pool)
            try:
                f = ImageFont.truetype(fp, int(sz * rng.uniform(0.95, 1.18)))
            except Exception:
                f = ImageFont.load_default()
            bg_c, fg_c, st_c = rng.choice(MAGAZINE_CUTOUTS)
            pad_x, pad_y = int(sz * 0.24), int(sz * 0.18)
            bw, bh = int(sz * 0.88) + pad_x * 2, int(sz * 1.18) + pad_y * 2
            tile = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
            td = ImageDraw.Draw(tile, "RGBA")
            poly = [
                (rng.randint(2, 10), rng.randint(2, 9)),
                (bw // 2 + rng.randint(-6, 6), rng.randint(0, 6)),
                (bw - rng.randint(2, 10), rng.randint(2, 9)),
                (bw - rng.randint(0, 7), bh // 2 + rng.randint(-6, 6)),
                (bw - rng.randint(2, 10), bh - rng.randint(2, 9)),
                (bw // 2 + rng.randint(-6, 6), bh - rng.randint(0, 6)),
                (rng.randint(2, 10), bh - rng.randint(2, 9)),
                (rng.randint(0, 7), bh // 2 + rng.randint(-6, 6)),
            ]
            td.polygon(poly, fill=(*bg_c, int(badge_alpha * 2.55)), outline=(255, 255, 255, 110))
            if sum(bg_c) > 620:
                for ly in range(8, bh - 8, 9):
                    td.line([(8, ly), (bw - 8, ly)], fill=(160, 150, 135, 75), width=2)
            bb = td.textbbox((0, 0), ch, font=f)
            tx, ty = (bw - (bb[2] - bb[0])) // 2 - bb[0], (bh - (bb[3] - bb[1])) // 2 - bb[1]
            if st_c:
                td.text((tx, ty), ch, font=f, fill=(*fg_c, 255), stroke_width=3, stroke_fill=(*st_c, 255))
            else:
                td.text((tx, ty), ch, font=f, fill=(*fg_c, 255))
            rot = tile.rotate(rng.uniform(-8.5, 8.5), expand=True, resample=Image.Resampling.BICUBIC)
            char_boxes.append((rot, rot.width + int(sz * 0.04)))
        row_w = sum(w_i for _, w_i in char_boxes)
        cur_x = (W - row_w) // 2
        for tile_im, adv in char_boxes:
            if tile_im is not None:
                canvas.alpha_composite(tile_im, (cur_x, cur_y + rng.randint(-int(sz * 0.07), int(sz * 0.07))))
            cur_x += adv
        cur_y += step_y

def render_frame_2x(w, h, visible_text, cursor_pos, cursor_on, font_path, font_size, text_col,
                    badge_idx, badge_col, badge_alpha, stroke_w, seed=888, selection=None, font_index=0):
    W, H = w * 2, h * 2
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pos = max(0, min(len(visible_text), cursor_pos))
    disp = (visible_text[:pos] + "|" + visible_text[pos:]) if cursor_on else visible_text
    lines = disp.split("\n") if disp else [""]
    if badge_idx == 6:
        _render_ransom_note(canvas, W, H, lines, font_path, font_size, badge_alpha, seed=seed)
        return canvas.resize((w, h), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(canvas, "RGBA")
    try:
        font = ImageFont.truetype(font_path, max(16, font_size * 2), index=font_index)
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
    if selection and badge_idx != 6:
        sel_start, sel_end = sorted(selection)
        line_y = (H - tot_h) // 2
        text_offset = 0
        for i, line in enumerate(lines):
            line_start, line_end = text_offset, text_offset + len(line)
            a, b = max(sel_start, line_start), min(sel_end, line_end)
            if b > a:
                prefix, chosen = line[:a - line_start], line[a - line_start:b - line_start]
                line_x = (W - line_widths[i]) // 2
                x1 = line_x + draw.textlength(prefix, font=font)
                x2 = x1 + draw.textlength(chosen, font=font)
                y1 = line_y - int(font_size * .12)
                y2 = line_y + line_heights[i] - int(font_size * .12)
                draw.rounded_rectangle((x1, y1, x2, y2), radius=max(4, font_size // 3), fill=(59, 130, 246, 105))
            line_y += line_heights[i]
            text_offset = line_end + 1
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
    try:
        wav_path = os.path.join(tmp_dir, "sound.wav")
        sf.write(wav_path, audio, 48000, subtype="PCM_24")
        fps = 30
        total_frames = int(total_dur * fps)
        font_index = cfg.get("font_index", 0)
        for f_idx in range(total_frames):
            t_now = f_idx / fps
            typed_count = sum(1 for ev_t, _ in events if ev_t <= t_now)
            sub = text[:typed_count]
            im = render_frame_2x(w, h, sub, len(sub), (int(t_now * 2.5) % 2 == 0),
                                 cfg["font_path"], cfg["font_size"], cfg["text_col"], cfg["badge_idx"],
                                 cfg["badge_col"], cfg["badge_alpha"], cfg["stroke"], seed=cfg["seed"],
                                 font_index=font_index)
            im.save(os.path.join(tmp_dir, f"f_{f_idx:05d}.png"), "PNG")
        if out_path.lower().endswith(".webm"):
            cmd = [ffmpeg, "-y", "-framerate", str(fps), "-i", os.path.join(tmp_dir, "f_%05d.png"),
                   "-i", wav_path, "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "4M",
                   "-c:a", "libopus", out_path]
        else:
            cmd = [ffmpeg, "-y", "-framerate", str(fps), "-i", os.path.join(tmp_dir, "f_%05d.png"),
                   "-i", wav_path, "-c:v", "prores_ks", "-profile:v", "4444",
                   "-pix_fmt", "yuva444p10le", "-c:a", "pcm_s24le", out_path]
        result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                text=True, errors="replace",
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        if result.returncode != 0:
            raise RuntimeError("FFmpeg не смог собрать видео.\n" + (result.stderr or "")[-1500:])
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
