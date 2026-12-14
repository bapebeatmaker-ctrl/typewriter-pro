import os
import re
import json
import math
import zlib
import random
import tempfile
from functools import lru_cache
import subprocess
from pathlib import Path
from io import BytesIO

import numpy as np
import soundfile as sf
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

LANGUAGES = {
    "Автоопределение": "auto",
    "Английский": "en", "Русский": "ru", "Немецкий": "de", "Французский": "fr",
    "Испанский": "es", "Итальянский": "it", "Португальский": "pt", "Украинский": "uk",
    "Белорусский": "be", "Польский": "pl", "Чешский": "cs", "Словацкий": "sk",
    "Болгарский": "bg", "Сербский": "sr", "Хорватский": "hr", "Словенский": "sl",
    "Румынский": "ro", "Венгерский": "hu", "Греческий": "el", "Турецкий": "tr",
    "Арабский": "ar", "Иврит": "he", "Персидский": "fa", "Хинди": "hi",
    "Бенгальский": "bn", "Урду": "ur", "Китайский": "zh-CN", "Японский": "ja",
    "Корейский": "ko", "Тайский": "th", "Вьетнамский": "vi", "Индонезийский": "id",
    "Малайский": "ms", "Тагальский": "tl", "Нидерландский": "nl", "Шведский": "sv",
    "Норвежский": "no", "Датский": "da", "Финский": "fi", "Исландский": "is",
    "Литовский": "lt", "Латышский": "lv", "Эстонский": "et", "Грузинский": "ka",
    "Армянский": "hy", "Азербайджанский": "az", "Казахский": "kk", "Узбекский": "uz",
    "Монгольский": "mn", "Непальский": "ne", "Тамильский": "ta", "Телугу": "te",
    "Маратхи": "mr", "Панджаби": "pa", "Суахили": "sw", "Африкаанс": "af",
    "Каталанский": "ca", "Баскский": "eu", "Галисийский": "gl", "Ирландский": "ga",
    "Валлийский": "cy", "Албанский": "sq", "Македонский": "mk", "Боснийский": "bs",
    "Люксембургский": "lb", "Мальтийский": "mt", "Латынь": "la", "Йоруба": "yo",
    "Зулу": "zu", "Амхарский": "am", "Пушту": "ps", "Кхмерский": "km",
    "Лаосский": "lo", "Бирманский": "my", "Сингальский": "si", "Гуджарати": "gu",
    "Каннада": "kn", "Малаялам": "ml", "Одиа": "or", "Ассамский": "as",
}
WHISPER_LANGUAGES = {
    "Автоопределение": "auto", "Русский": "ru", "Английский": "en",
    "Немецкий": "de", "Французский": "fr", "Испанский": "es", "Итальянский": "it",
    "Португальский": "pt", "Украинский": "uk", "Белорусский": "be", "Польский": "pl",
    "Чешский": "cs", "Словацкий": "sk", "Болгарский": "bg", "Сербский": "sr",
    "Хорватский": "hr", "Румынский": "ro", "Венгерский": "hu", "Греческий": "el",
    "Турецкий": "tr", "Арабский": "ar", "Иврит": "he", "Персидский": "fa",
    "Бенгальский": "bn", "Урду": "ur", "Китайский": "zh", "Японский": "ja",
    "Корейский": "ko", "Тайский": "th", "Вьетнамский": "vi", "Индонезийский": "id",
    "Нидерландский": "nl", "Шведский": "sv", "Норвежский": "no", "Датский": "da",
    "Финский": "fi", "Исландский": "is", "Литовский": "lt", "Латышский": "lv",
    "Эстонский": "et", "Грузинский": "ka", "Армянский": "hy", "Азербайджанский": "az",
    "Казахский": "kk", "Узбекский": "uz", "Монгольский": "mn", "Непальский": "ne",
    "Тамильский": "ta", "Телугу": "te", "Маратхи": "mr", "Панджаби": "pa",
    "Суахили": "sw", "Африкаанс": "af", "Каталанский": "ca",
}

SUBTITLE_LAYOUTS = [
    "Весь экран (как сейчас)",
    "Низ экрана — 2 полки",
    "Низ экрана — 3 полки",
    "По одному слову",
]

def _ffmpeg():
    return imageio_ffmpeg.get_ffmpeg_exe()

def probe_media(path):
    exe = _ffmpeg()
    p = subprocess.run([exe, "-hide_banner", "-i", path], capture_output=True, text=True, errors="replace",
                       creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    info = p.stderr
    m = re.search(r"\b(\d{2,5})x(\d{2,5})\b", info)
    dims = (int(m.group(1)), int(m.group(2))) if m else (1080, 1920)
    has_video = bool(re.search(r"Stream #\S+.*Video:", info))
    return dims, has_video

def load_video_preview(path):
    p = subprocess.run([_ffmpeg(), "-hide_banner", "-loglevel", "error", "-ss", "0",
                        "-i", path, "-frames:v", "1", "-f", "image2pipe",
                        "-vcodec", "png", "pipe:1"], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    if p.returncode != 0 or not p.stdout:
        return None
    try:
        return Image.open(BytesIO(p.stdout)).convert("RGB")
    except Exception:
        return None

def extract_audio(path, output_wav):
    cmd = [_ffmpeg(), "-y", "-i", path, "-vn", "-ac", "1", "-ar", "16000",
           "-c:a", "pcm_s16le", output_wav]
    p = subprocess.run(cmd, capture_output=True, text=True, errors="replace",
                       creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    if p.returncode != 0 or not os.path.exists(output_wav) or os.path.getsize(output_wav) < 1000:
        raise RuntimeError("Не удалось извлечь аудио. Проверь, что в файле действительно есть звук.\n" + p.stderr[-1400:])
    return float(sf.info(output_wav).duration)

def transcribe_media(path, model_size="small", source_language="auto", target_language="ru",
                     translate=False, progress=None):
    """Returns timed subtitle items. The speech model is downloaded on first use."""
    progress = progress or (lambda value, message: None)
    work = tempfile.mkdtemp(prefix="typewriter_subs_")
    wav = os.path.join(work, "source.wav")
    try:
        progress(5, "Извлекаю звуковую дорожку…")
        duration = extract_audio(path, wav)
        progress(12, "Загружаю модель распознавания…")
        from faster_whisper import WhisperModel
        cache = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "TYPEWRITER_PRO", "models")
        os.makedirs(cache, exist_ok=True)
        model = WhisperModel(model_size, device="cpu", compute_type="int8", download_root=cache)
        lang = None if source_language == "auto" else source_language
        segments_iter, info = model.transcribe(
            wav, language=lang, word_timestamps=True, vad_filter=False,
            beam_size=5, condition_on_previous_text=True
        )
        segments = []
        for seg in segments_iter:
            words = []
            if seg.words:
                for word in seg.words:
                    txt = (word.word or "").strip()
                    if txt:
                        words.append({"text": txt, "start": max(0.0, float(word.start)),
                                      "end": max(float(word.start) + 0.02, float(word.end))})
            if not words and seg.text.strip():
                raw = seg.text.strip().split()
                span = max(0.05, float(seg.end) - float(seg.start))
                words = [{"text": w, "start": float(seg.start) + i * span / len(raw),
                          "end": float(seg.start) + (i + 1) * span / len(raw)} for i, w in enumerate(raw)]
            if words:
                segments.append({"start": float(seg.start), "end": float(seg.end),
                                 "text": seg.text.strip(), "words": words})
        if not segments:
            raise RuntimeError("Речь не распознана. Попробуй модель medium или проверь качество записи.")
        detected = getattr(info, "language", None) or source_language or "auto"
        progress(65, f"Речь распознана ({detected}). Подготавливаю субтитры…")
        if translate and target_language and target_language not in ("auto", detected):
            try:
                from deep_translator import GoogleTranslator
                translator = GoogleTranslator(source=detected if detected != "auto" else "auto",
                                              target=target_language)
                texts = [s["text"] for s in segments]
                translated = translator.translate_batch(texts)
                for seg, translated_text in zip(segments, translated):
                    tokens = (translated_text or "").strip().split()
                    if not tokens:
                        tokens = seg["text"].split()
                    source_words = sorted(seg["words"], key=lambda word: (float(word["start"]), float(word["end"])))
                    def source_time(position):
                        if position <= 0:
                            return source_words[0]["start"]
                        if position >= len(source_words):
                            return source_words[-1]["end"]
                        word_index = min(len(source_words) - 1, int(position))
                        fraction = position - word_index
                        word = source_words[word_index]
                        return word["start"] + (word["end"] - word["start"]) * fraction
                    aligned = []
                    for i, token in enumerate(tokens):
                        p0 = i * len(source_words) / len(tokens)
                        p1 = (i + 1) * len(source_words) / len(tokens)
                        aligned.append({"text": token, "start": source_time(p0),
                                        "end": max(source_time(p0) + 0.02, source_time(p1))})
                    seg["words"] = aligned
                    seg["text"] = translated_text or seg["text"]
            except Exception as exc:
                raise RuntimeError("Не удалось перевести текст. Проверь интернет-соединение и выбранный язык.\n" + str(exc))
        segments.sort(key=lambda segment: (float(segment["start"]), float(segment["end"])))
        progress(85, "Собираю слова и временные метки…")
        all_words = []
        for seg_index, seg in enumerate(segments):
            for word in seg["words"]:
                all_words.append({**word, "segment": seg_index,
                                  "visible_until": float(seg["end"])})
        all_words.sort(key=lambda word: (float(word["start"]), float(word["end"])))
        dimensions, has_video = probe_media(path)
        progress(100, "Готово")
        return {"segments": segments, "words": all_words, "duration": duration,
                "detected_language": detected, "dimensions": dimensions,
                "has_video": has_video}
    finally:
        try:
            import shutil
            shutil.rmtree(work, ignore_errors=True)
        except Exception:
            pass

def make_items(data, mode):
    if mode in ("Буквы по времени", "Каждое слово сразу"):
        items = [dict(w, x=0.5, y=0.82, mode=mode) for w in data["words"]]
        by_segment = {}
        for item in items:
            by_segment.setdefault(item.get("segment", 0), []).append(item)
        for group in by_segment.values():
            group.sort(key=lambda item: (float(item["start"]), float(item["end"])))
            rows, row, used = [], [], 0.0
            max_line_width, gap = 0.82, 0.035
            for item in group:
                word_width = min(0.76, max(0.09, len(str(item["text"])) * 0.028 + 0.055))
                needed = word_width if not row else word_width + gap
                if row and used + needed > max_line_width:
                    rows.append(row)
                    row, used, needed = [], 0.0, word_width
                row.append((item, word_width))
                used += needed
            if row:
                rows.append(row)
            row_step = min(0.085, 0.80 / max(1, len(rows) - 1))
            first_y = 0.5 - (len(rows) - 1) * row_step / 2.0
            for row_index, row_items in enumerate(rows):
                line_width = sum(width for _, width in row_items) + gap * max(0, len(row_items) - 1)
                cursor = 0.5 - line_width / 2.0
                y = first_y + row_index * row_step
                for item, word_width in row_items:
                    item["layout_rows"] = len(rows)
                    item["x"] = cursor + word_width / 2.0
                    item["y"] = min(0.94, y)
                    item["visible_until"] = max(float(item.get("visible_until", item["end"])),
                                                float(item["end"]))
                    cursor += word_width + gap
    else:
        grouped = []
        for seg in data["segments"]:
            words = sorted(seg["words"], key=lambda word: (float(word["start"]), float(word["end"])))
            grouped.append({"text": " ".join(w["text"] for w in words),
                            "start": seg["start"], "end": seg["end"],
                            "visible_until": seg["end"]})
        merged, pending = [], None
        for item in grouped:
            if pending is None:
                pending = dict(item)
            else:
                pending["text"] += " " + item["text"]
                pending["end"] = item["end"]
                pending["visible_until"] = item["visible_until"]
            if len(pending["text"].split()) >= 3:
                merged.append(pending)
                pending = None
        if pending:
            if merged:
                merged[-1]["text"] += " " + pending["text"]
                merged[-1]["end"] = pending["end"]
                merged[-1]["visible_until"] = pending["visible_until"]
            else:
                merged.append(pending)
        items = [dict(item, x=0.5, y=0.82, mode=mode) for item in merged]
        items.sort(key=lambda item: (float(item["start"]), float(item["end"])))
    return items

def layout_word_items(items, font_path, font_size, canvas_size):
    """Arrange words by timed segment and place simultaneous segments on separate lanes."""
    try:
        font = ImageFont.truetype(font_path, max(10, int(font_size)))
    except Exception:
        font = ImageFont.load_default()
    probe = ImageDraw.Draw(Image.new("RGBA", (2, 2)))
    canvas_w, canvas_h = canvas_size
    groups = {}
    for item in items:
        if item.get("mode") in ("Буквы по времени", "Каждое слово сразу"):
            groups.setdefault(item.get("segment", 0), []).append(item)

    prepared = []
    for segment_id, group in groups.items():
        group.sort(key=lambda item: (float(item.get("start", 0.0)),
                                     float(item.get("end", 0.0))))
        rows, row, used = [], [], 0.0
        gap, max_width = 0.035, 0.88
        for item in group:
            word = str(item.get("text", ""))
            measured = probe.textlength(word, font=font) / max(1, canvas_w)
            word_width = min(0.78, max(0.045, measured + 0.018))
            needed = word_width if not row else word_width + gap
            if row and used + needed > max_width:
                rows.append(row)
                row, used, needed = [], 0.0, word_width
            row.append((item, word_width))
            used += needed
        if row:
            rows.append(row)
        seg_start = min(float(item.get("start", 0.0)) for item in group)
        seg_end = max(float(item.get("end", item.get("start", 0.0))) for item in group)
        prepared.append({"start": seg_start, "end": seg_end, "rows": rows})

    lanes = []
    for segment in sorted(prepared, key=lambda g: (g["start"], g["end"])):
        lane_index = next((i for i, lane in enumerate(lanes)
                           if lane["available_at"] <= segment["start"]), None)
        if lane_index is None:
            lane_index = len(lanes)
            lanes.append({"available_at": float("-inf"), "segments": []})
        lanes[lane_index]["available_at"] = segment["end"]
        lanes[lane_index]["segments"].append(segment)
        segment["lane"] = lane_index

    lane_heights = [max((len(seg["rows"]) for seg in lane["segments"]), default=1)
                    for lane in lanes]
    total_rows = max(1, sum(lane_heights))
    row_step = min(0.105, 0.82 / max(1, total_rows - 1))
    first_y = 0.5 - (total_rows - 1) * row_step / 2.0
    lane_offsets = []
    offset = 0
    for height in lane_heights:
        lane_offsets.append(offset)
        offset += height

    for segment in prepared:
        lane_offset = lane_offsets[segment["lane"]]
        for row_index, row_items in enumerate(segment["rows"]):
            line_width = sum(width for _, width in row_items) + 0.035 * max(0, len(row_items) - 1)
            cursor = 0.5 - line_width / 2.0
            y = first_y + (lane_offset + row_index) * row_step
            for item, word_width in row_items:
                item["x"] = cursor + word_width / 2.0
                item["y"] = y
                item["layout_rows"] = total_rows
                cursor += word_width + 0.035
    return items

def layout_shelf_items(items, font_path, font_size, canvas_size, shelves):
    """Субтитры только внизу кадра: 2 или 3 полки, видео сверху остаётся видимым."""
    try:
        font = ImageFont.truetype(font_path, max(10, int(font_size)))
    except Exception:
        font = ImageFont.load_default()
    probe = ImageDraw.Draw(Image.new("RGBA", (2, 2)))
    canvas_w, _ = canvas_size
    shelves = max(1, int(shelves))
    row_step = 0.085 if shelves <= 2 else 0.075
    bottom_y = 0.94
    gap, max_width = 0.035, 0.90
    groups, phrases = {}, []
    for item in items:
        if item.get("mode") in ("Буквы по времени", "Каждое слово сразу"):
            groups.setdefault(item.get("segment", 0), []).append(item)
        else:
            phrases.append(item)
    for group in groups.values():
        group.sort(key=lambda item: (float(item.get("start", 0.0)), float(item.get("end", 0.0))))
        rows, row, used = [], [], 0.0
        for item in group:
            word = str(item.get("text", ""))
            measured = probe.textlength(word, font=font) / max(1, canvas_w)
            word_width = min(0.80, max(0.045, measured + 0.018))
            needed = word_width if not row else word_width + gap
            if row and used + needed > max_width:
                rows.append(row)
                row, used, needed = [], 0.0, word_width
            row.append((item, word_width))
            used += needed
        if row:
            rows.append(row)
        seg_end = max(float(item.get("end", item.get("start", 0.0))) for item in group)
        pages = [rows[i:i + shelves] for i in range(0, len(rows), shelves)]
        page_starts = [min(float(item.get("start", 0.0)) for item, _ in page[0]) for page in pages]
        for page_index, page in enumerate(pages):
            page_end = page_starts[page_index + 1] if page_index + 1 < len(pages) else seg_end
            for row_index, row_items in enumerate(page):
                y = bottom_y - (len(page) - 1 - row_index) * row_step
                line_width = sum(width for _, width in row_items) + gap * max(0, len(row_items) - 1)
                cursor = 0.5 - line_width / 2.0
                for item, word_width in row_items:
                    item["x"] = cursor + word_width / 2.0
                    item["y"] = y
                    item["layout_rows"] = shelves
                    item["visible_until"] = max(float(item.get("end", 0.0)), page_end)
                    cursor += word_width + gap
    for item in phrases:
        item["x"], item["y"], item["layout_rows"] = 0.5, bottom_y, 1
    return items

def layout_single_word_items(items):
    """Одно слово за раз по центру внизу — максимум видео видно."""
    words = [item for item in items if item.get("mode") in ("Буквы по времени", "Каждое слово сразу")]
    words.sort(key=lambda item: (float(item.get("start", 0.0)), float(item.get("end", 0.0))))
    for index, item in enumerate(words):
        item["x"], item["y"], item["layout_rows"] = 0.5, 0.88, 1
        next_start = float(words[index + 1].get("start", 0.0)) if index + 1 < len(words) else float("inf")
        end = float(item.get("end", 0.0))
        item["visible_until"] = max(end, min(float(item.get("visible_until", end)), next_start))
    for item in items:
        if item.get("mode") not in ("Буквы по времени", "Каждое слово сразу"):
            item["x"], item["y"], item["layout_rows"] = 0.5, 0.88, 1
    return items

def apply_subtitle_layout(items, font_path, font_size, canvas_size, layout):
    if layout == "Низ экрана — 2 полки":
        return layout_shelf_items(items, font_path, font_size, canvas_size, 2)
    if layout == "Низ экрана — 3 полки":
        return layout_shelf_items(items, font_path, font_size, canvas_size, 3)
    if layout == "По одному слову":
        return layout_single_word_items(items)
    return layout_word_items(items, font_path, font_size, canvas_size)

def wrap_text_to_width(text, font, max_width, draw):
    """Wrap phrase subtitles by measured font width, preserving real spaces."""
    lines = []
    for paragraph in str(text).splitlines() or [str(text)]:
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = ""
        for word in words:
            candidate = word if not current else current + " " + word
            if current and draw.textlength(candidate, font=font) > max_width:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
    return "\n".join(lines) if lines else str(text)

def _font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()

@lru_cache(maxsize=1)
def _subtitle_ransom_font_pool():
    # Пул хранит (путь, face_index): у .ttc кириллица может быть только в одной из граней.
    try:
        from font_engine import scan_bilingual_fonts
        return tuple((entry["path"], int(entry.get("index", 0))) for entry in scan_bilingual_fonts())
    except Exception:
        return ()

@lru_cache(maxsize=8192)
def _font_covers(path, index, char):
    """Реальная проверка глифа: сравниваем растр буквы с растром заведомо отсутствующего символа."""
    try:
        f = ImageFont.truetype(path, 24, index=index)
        im_char = Image.new("L", (64, 64), 0)
        ImageDraw.Draw(im_char).text((4, 4), char, font=f, fill=255)
        im_missing = Image.new("L", (64, 64), 0)
        ImageDraw.Draw(im_missing).text((4, 4), "\uffff", font=f, fill=255)
        a = np.asarray(im_char)
        b = np.asarray(im_missing)
        if int(a.sum()) < 20:
            return False
        return not np.array_equal(a, b)
    except Exception:
        return False

def _pick_letter_font(rng, pool, fallback_font, char, size):
    """Выбирает шрифт, в котором буква РЕАЛЬНО есть. Никаких квадратов-пустышек."""
    if pool:
        first = rng.randrange(len(pool))
        path, index = pool[first]
        if _font_covers(path, index, char):
            try:
                return ImageFont.truetype(path, size, index=index)
            except Exception:
                pass
        order = list(range(len(pool)))
        rng.shuffle(order)
        for i in order:
            path, index = pool[i]
            if _font_covers(path, index, char):
                try:
                    return ImageFont.truetype(path, size, index=index)
                except Exception:
                    continue
    fonts_dir = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    for name in ("arial.ttf", "arialbd.ttf", "georgia.ttf", "times.ttf", "verdana.ttf",
                 "tahoma.ttf", "cour.ttf", "trebuc.ttf", "comic.ttf", "impact.ttf"):
        path = os.path.join(fonts_dir, name)
        if os.path.isfile(path) and _font_covers(path, 0, char):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return _font(fallback_font, size)

@lru_cache(maxsize=192)
def _ransom_tiles(text, start_ms, font_size, badge_alpha, fallback_font):
    """Газетные вырезки: стабильные для всего слова, кэш + суперсэмплинг 2x.
    Буква НЕ меняет шрифт/цвет/поворот при появлении следующих букв — каши больше нет."""
    pool = _subtitle_ransom_font_pool()
    seed = (zlib.crc32(str(text).encode("utf-8", "replace")) ^ (int(start_ms) & 0xFFFFFFFF)) & 0xFFFFFFFF
    rng = random.Random(seed)
    palette = [
        ((228, 30, 99), (255, 255, 255)), ((245, 240, 228), (22, 22, 24)),
        ((37, 99, 235), (255, 255, 255)), ((250, 204, 21), (20, 20, 22)),
        ((24, 24, 27), (255, 255, 255)), ((220, 38, 38), (250, 204, 21))
    ]
    probe = ImageDraw.Draw(Image.new("RGBA", (2, 2)))
    S = 2
    fs = max(10, int(font_size))
    alpha = max(0, min(255, int(255 * badge_alpha / 100)))
    tiles = []
    for char in str(text):
        if char.isspace():
            tiles.append((None, max(4, fs // 3), 0))
            continue
        letter_font = _pick_letter_font(rng, pool, fallback_font, char,
                                        max(10, int(fs * S * rng.uniform(0.92, 1.12))))
        bg, fg = rng.choice(palette)
        bb = probe.textbbox((0, 0), char, font=letter_font)
        cw = max(fs * S, bb[2] - bb[0] + fs * S // 3)
        ch = max(fs * S + 4 * S, bb[3] - bb[1] + fs * S // 4)
        tile = Image.new("RGBA", (cw, ch), (*bg, alpha))
        td = ImageDraw.Draw(tile)
        td.text(((cw - (bb[2] - bb[0])) // 2 - bb[0], (ch - (bb[3] - bb[1])) // 2 - bb[1]),
                char, font=letter_font, fill=(*fg, 255))
        td.rectangle((0, 0, cw - 1, ch - 1), outline=(255, 255, 255, 70))
        rotated = tile.rotate(rng.uniform(-5.0, 5.0), expand=True, resample=Image.Resampling.BICUBIC)
        small = rotated.resize((max(1, rotated.width // S), max(1, rotated.height // S)),
                               Image.Resampling.LANCZOS)
        tiles.append((small, small.width + max(2, fs // 6), rng.randint(-max(1, fs // 12), max(1, fs // 12))))
    return tuple(tiles)

def _draw_item(draw, item, t, canvas_size, font, font_size, text_rgb, badge_rgb, badge_alpha, stroke, badge_idx=2, size_already_fitted=False):
    start, end = float(item["start"]), max(float(item["start"]) + 0.03, float(item["end"]))
    visible_until = max(end, float(item.get("visible_until", end)))
    if t < start or t > visible_until:
        return
    text = item["text"]
    if item.get("mode") == "Буквы по времени" and t < end:
        ratio = max(0.0, min(1.0, (t - start) / max(0.03, end - start)))
        count = max(1, min(len(text), int(math.ceil(len(text) * ratio))))
        text = text[:count]
    layout_rows = max(1, int(item.get("layout_rows", 1)))
    if layout_rows > 1 and not size_already_fitted:
        row_step = min(0.085, 0.80 / max(1, layout_rows - 1))
        cap = 0.60 if badge_idx == 6 else 0.72
        font_size = min(font_size, max(10, int(canvas_size[1] * row_step * cap)))
    f = _font(font, font_size)
    safe_width = max(20, canvas_size[0] - 2 * max(8, canvas_size[0] // 30))
    if item.get("mode") == "Фраза (от 3 слов)":
        text = wrap_text_to_width(text, f, safe_width, draw)
    box = draw.multiline_textbbox((0, 0), text, font=f, spacing=max(2, font_size // 4),
                                  stroke_width=stroke)
    tw, th = box[2] - box[0], box[3] - box[1]
    if tw > safe_width and badge_idx != 6:
        f = _font(font, max(10, int(font_size * safe_width / max(1, tw))))
        box = draw.multiline_textbbox((0, 0), text, font=f, spacing=max(2, font_size // 4),
                                      stroke_width=stroke)
        tw, th = box[2] - box[0], box[3] - box[1]
    cx, cy = int(item.get("x", 0.5) * canvas_size[0]), int(item.get("y", 0.8) * canvas_size[1])
    pad_x, pad_y = max(8, canvas_size[0] // 100), max(5, canvas_size[1] // 180)
    safe_x = max(pad_x + stroke, tw // 2 + pad_x)
    safe_y = max(pad_y + stroke, th // 2 + pad_y)
    cx = max(safe_x, min(canvas_size[0] - safe_x, cx))
    cy = max(safe_y, min(canvas_size[1] - safe_y, cy))
    x0, y0, x1, y1 = cx - tw // 2 - pad_x, cy - th // 2 - pad_y, cx + tw // 2 + pad_x, cy + th // 2 + pad_y
    if badge_idx == 6 and text:
        tiles = _ransom_tiles(str(item["text"]), int(start * 1000), int(font_size), int(badge_alpha), font)
        visible = tiles[:len(text)]
        total_w = sum(advance for _, advance, _ in visible)
        cursor_x = max(0, min(canvas_size[0] - total_w, cx - total_w // 2))
        top_y = max(0, min(canvas_size[1] - font_size * 2, cy - font_size // 2))
        target = draw._image
        for tile, advance, dy in visible:
            if tile is not None:
                target.alpha_composite(tile, (int(cursor_x), int(top_y + dy)))
            cursor_x += advance
    else:
        if badge_alpha > 0:
            draw.rounded_rectangle((x0, y0, x1, y1), radius=max(4, canvas_size[1] // 100),
                                   fill=(*badge_rgb, int(255 * badge_alpha / 100)))
        draw.multiline_text((cx - tw // 2 - box[0], cy - th // 2 - box[1]), text, font=f,
                            fill=(*text_rgb, 255), spacing=max(2, font_size // 4),
                            stroke_width=stroke, stroke_fill=(0, 0, 0, 255))

def export_subtitles(input_path, output_path, items, duration, style,
                     progress=None, output_size=None, keyboard_audio=None):
    """Render subtitles at the chosen canvas size and preserve/mix the source audio."""
    progress = progress or (lambda value, message: None)
    (source_width, source_height), has_video = probe_media(input_path)
    width, height = output_size or (source_width, source_height)
    fps = 30
    ffmpeg = _ffmpeg()
    raw_input = ["-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{width}x{height}",
                 "-r", str(fps), "-i", "pipe:0"]
    keyboard_path = None
    if keyboard_audio is not None:
        fd, keyboard_path = tempfile.mkstemp(prefix="typewriter_keyboard_", suffix=".wav")
        os.close(fd)
        sf.write(keyboard_path, keyboard_audio, 48000, subtype="PCM_16")

    if output_path.lower().endswith(".mp4"):
        if not has_video:
            raise RuntimeError("MP4 с вшитыми субтитрами требует видеофайл.")
        cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", input_path,
               *raw_input]
        if keyboard_path:
            cmd += ["-i", keyboard_path]
            video_filter = (f"[0:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
                            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2[base];"
                            "[base][1:v]overlay=0:0:shortest=1[v];"
                            "[0:a][2:a]amix=inputs=2:duration=first:dropout_transition=0[a]")
            maps = ["-map", "[v]", "-map", "[a]"]
        else:
            video_filter = (f"[0:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
                            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2[base];"
                            "[base][1:v]overlay=0:0:shortest=1[v]")
            maps = ["-map", "[v]", "-map", "0:a?"]
        cmd += ["-filter_complex", video_filter, *maps, "-c:v", "libx264",
                "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-shortest", output_path]
    else:
        cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", *raw_input,
               "-i", input_path]
        if keyboard_path:
            cmd += ["-i", keyboard_path,
                    "-filter_complex",
                    "[1:a][2:a]amix=inputs=2:duration=first:dropout_transition=0[a]",
                    "-map", "0:v", "-map", "[a]"]
        else:
            cmd += ["-map", "0:v", "-map", "1:a?"]
        cmd += ["-c:v", "prores_ks", "-profile:v", "4444",
                "-pix_fmt", "yuva444p10le", "-c:a", "pcm_s24le",
                "-shortest", output_path]

    process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                               stderr=subprocess.PIPE,
                               creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    try:
        total = max(1, int(math.ceil(duration * fps)))
        for frame_no in range(total):
            t = frame_no / fps
            image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            draw = ImageDraw.Draw(image, "RGBA")
            for item in items:
                _draw_item(draw, item, t, (width, height), style["font_path"],
                           style["font_size"], style["text_color"], style["badge_color"],
                           style["badge_alpha"], style["stroke"], style.get("badge_idx", 2))
            process.stdin.write(image.tobytes())
            if frame_no % max(1, fps * 2) == 0:
                progress(int(10 + 85 * frame_no / total), "Рендерю субтитры…")
        process.stdin.close()
        error = process.stderr.read().decode("utf-8", errors="replace")
        code = process.wait()
        if code != 0:
            raise RuntimeError("Не удалось сохранить файл.\n" + error[-2200:])
        progress(100, "Экспорт завершён")
    except Exception:
        try:
            process.kill()
        except Exception:
            pass
        raise
    finally:
        if keyboard_path:
            try:
                os.remove(keyboard_path)
            except OSError:
                pass
