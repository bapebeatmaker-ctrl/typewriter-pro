import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageTk

FONT_CATS = [
    "Все шрифты компьютера",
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

def _font_files():
    """Find bundled, system-wide and per-user Windows font files."""
    windows = os.environ.get("WINDIR", "C:\\Windows")
    folders = [
        _get_bundled_dir(),
        os.path.join(windows, "Fonts"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"),
    ]
    paths = set()
    extensions = (".ttf", ".otf", ".ttc")
    for folder in folders:
        if folder and os.path.isdir(folder):
            try:
                for filename in os.listdir(folder):
                    if filename.lower().endswith(extensions):
                        paths.add(os.path.abspath(os.path.join(folder, filename)))
            except OSError:
                pass

    # Include fonts registered by Windows even when stored outside Fonts folders.
    if sys.platform == "win32":
        try:
            import winreg
            keys = [
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"),
                (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"),
            ]
            for hive, key_path in keys:
                try:
                    key = winreg.OpenKey(hive, key_path)
                except OSError:
                    continue
                with key:
                    index = 0
                    while True:
                        try:
                            _name, value, _kind = winreg.EnumValue(key, index)
                            index += 1
                        except OSError:
                            break
                        if not isinstance(value, str):
                            continue
                        candidate = value if os.path.isabs(value) else os.path.join(windows, "Fonts", value)
                        if os.path.isfile(candidate) and candidate.lower().endswith(extensions):
                            paths.add(os.path.abspath(candidate))
        except Exception:
            pass
    return sorted(paths, key=lambda p: os.path.basename(p).casefold())

def scan_bilingual_fonts():
    """List every readable installed font; do not filter out fonts without Cyrillic."""
    found = []
    for path in _font_files():
        # A TTC file may contain several separate font faces.
        for face_index in range(32):
            try:
                font = ImageFont.truetype(path, 20, index=face_index)
                family, style = font.getname()
                label = family + (" (" + style + ")" if style and style.lower() != "regular" else "")
                found.append({
                    "name": label,
                    "path": path,
                    "index": face_index,
                    "cat": _classify_font(label.lower()),
                })
            except Exception:
                break
    # Remove duplicate registrations of the same family/style, keeping first path.
    unique = {}
    for item in found:
        unique.setdefault(item["name"].casefold(), item)
    return sorted(unique.values(), key=lambda item: item["name"].casefold())

def render_font_badge(font_info, width=250, height=34):
    """Render a font preview safely; a damaged font must never stop the picker."""
    im = Image.new("RGBA", (width, height), (32, 35, 42, 255))
    draw = ImageDraw.Draw(im)
    label = str(font_info.get("name", "Unknown font"))[:24]
    try:
        preview_font = ImageFont.truetype(
            font_info["path"], 17, index=font_info.get("index", 0)
        )
        draw.text((10, 6), label, font=preview_font, fill=(240, 244, 248, 255))
    except Exception:
        # Some Windows fonts can be opened but fail later inside Pillow's
        # FreeType renderer ("invalid reference"). Retry with a known system
        # font, not the failing face.
        fallback_paths = [
            os.path.join(os.environ.get("WINDIR", "C:\\\\Windows"), "Fonts", "arial.ttf"),
            os.path.join(os.environ.get("WINDIR", "C:\\\\Windows"), "Fonts", "segoeui.ttf"),
        ]
        rendered = False
        for fallback_path in fallback_paths:
            try:
                if not os.path.isfile(fallback_path):
                    continue
                fallback_font = ImageFont.truetype(fallback_path, 15)
                draw.text((10, 7), label, font=fallback_font,
                          fill=(240, 244, 248, 255))
                rendered = True
                break
            except Exception:
                continue
        if not rendered:
            # Pillow's built-in font is the final safety net. Restrict its
            # text to printable ASCII so unsupported glyphs cannot crash it.
            safe_label = label.encode("ascii", "replace").decode("ascii")
            try:
                draw.text((10, 7), safe_label, font=ImageFont.load_default(),
                          fill=(240, 244, 248, 255))
            except Exception:
                draw.text((10, 7), "Font preview unavailable",
                          font=ImageFont.load_default(),
                          fill=(240, 244, 248, 255))
    return ImageTk.PhotoImage(im)
