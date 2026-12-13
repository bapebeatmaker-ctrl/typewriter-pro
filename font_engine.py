import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageTk

FONT_CATS = [
    "Все (Кириллица + Латиница)",
    "Смешные и комические",
    "Динамические и ударные",
    "Царственные и классика",
    "Военные и строгие",
    "Рукописные и почерк",
    "Газетные и редакционные",
]

def _get_bundled_dir():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "bundled_fonts")

def _supports_ru_en(font_path):
    try:
        f = ImageFont.truetype(font_path, 24)
        im_ru = Image.new("L", (40, 30), 0)
        ImageDraw.Draw(im_ru).text((2, 2), "Ж", font=f, fill=255)
        im_en = Image.new("L", (40, 30), 0)
        ImageDraw.Draw(im_en).text((2, 2), "R", font=f, fill=255)
        im_box = Image.new("L", (40, 30), 0)
        ImageDraw.Draw(im_box).text((2, 2), "\uffff", font=f, fill=255)
        a_ru, a_en, a_bx = np.array(im_ru), np.array(im_en), np.array(im_box)
        if np.sum(a_ru > 50) < 8 or np.sum(a_en > 50) < 8:
            return False
        return not np.array_equal(a_ru, a_bx)
    except Exception:
        return False

def _classify_font(name_low):
    if any(k in name_low for k in ["comic", "lobster", "pacifico", "pangolin", "neucha", "amatic", "comfortaa", "joker", "chiller", "curlz"]):
        return "Смешные и комические"
    if any(k in name_low for k in ["impact", "russo", "rubik", "oswald", "black", "heavy", "ultra", "extra", "bebas", "anton", "franklin", "montserrat"]):
        return "Динамические и ударные"
    if any(k in name_low for k in ["times", "newspaper", "oldstyle", "old style", "pt serif", "merriweather", "lora", "literata", "liberation serif", "serif"]):
        return "Газетные и редакционные"
    if any(k in name_low for k in ["georgia", "palatino", "garamond", "cambria", "book", "playfair", "cinzel", "constan"]):
        return "Царственные и классика"
    if any(k in name_low for k in ["consola", "cour", "mono", "press", "lucida", "bahnschrift", "tahoma", "verdana", "arial", "calibri", "segoe", "trebuc"]):
        return "Военные и строгие"
    if any(k in name_low for k in ["script", "caveat", "marck", "bad", "brush", "hand", "italic", "segoepr", "segoesc", "gabriola", "freestyle"]):
        return "Рукописные и почерк"
    return "Динамические и ударные"

def scan_bilingual_fonts():
    dirs = [_get_bundled_dir(), os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts")]
    found, seen = [], set()

    for d in dirs:
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.lower().endswith((".ttf", ".otf", ".ttc")):
                continue
            full = os.path.join(d, fn)
            try:
                f_obj = ImageFont.truetype(full, 20)
                fam, style = f_obj.getname()
                label = f"{fam} ({style})" if style and style.lower() != "regular" else fam
                if label in seen:
                    continue
                if _supports_ru_en(full):
                    seen.add(label)
                    found.append({"name": label, "path": full, "cat": _classify_font(label.lower())})
            except Exception:
                continue
    return found

def render_font_badge(font_info, width=250, height=34):
    im = Image.new("RGBA", (width, height), (32, 35, 42, 255))
    draw = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype(font_info["path"], 17)
    except Exception:
        f = ImageFont.load_default()
    draw.text((10, 6), font_info["name"][:24], font=f, fill=(240, 244, 248, 255))
    return ImageTk.PhotoImage(im)
