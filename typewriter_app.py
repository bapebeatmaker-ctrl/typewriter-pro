import os
import time
import random
import threading
import subprocess
import tempfile
import tkinter as tk
from tkinter import filedialog, colorchooser, messagebox
from tkinterdnd2 import TkinterDnD
from PIL import Image, ImageTk, ImageDraw, ImageFont
import numpy as np
import soundfile as sf
import imageio_ffmpeg
import sounddevice as sd
from kbd_sound import SOUND_PROFILES, build_synced_audio, preview_profile, warm_sound_previews
from font_engine import scan_bilingual_fonts
from font_picker import VisualFontPicker
from type_render import BADGE_STYLES, build_typing_timeline, render_frame_2x, export_transparent_video
from ui_panels import RightControlPanel
from subtitles_engine import transcribe_media, make_items, probe_media, load_video_preview, export_subtitles, wrap_text_to_width, layout_word_items, apply_subtitle_layout, _draw_item as render_subtitle_item

class TypewriterProApp:
    def __init__(self, root):
        self.root = root
        self.root.app_ref = self
        self.root.title("TYPEWRITER PRO — Кириллица / Латиница + Синхронный Звук")
        self.root.geometry("1180x950")
        self.root.minsize(1180, 820)
        self.root.configure(bg="#13151a")
        self.root.resizable(False, True)
        self.fonts = scan_bilingual_fonts() or [{"name": "Arial", "path": "arial.ttf", "cat": "Все"}]
        self.cur_font = self.fonts[0]
        self.text_str = ""
        self.cursor_idx = 0
        self.selection_anchor = None
        self.undo_stack = []
        self.redo_stack = []
        self.text_selecting = False
        self.ransom_seed = random.randint(1, 9999999)
        self.text_col, self.badge_col = (255, 255, 255), (220, 38, 38)
        self.custom_wav, self.playing = None, False
        self.custom_sound_active = False
        self.selected_sound_profile = SOUND_PROFILES[0]
        self._sound_keyboard_navigation = False
        self._last_preview_key = None
        self._watched_sound_value = SOUND_PROFILES[0]
        self.subtitle_window = None
        self.subtitle_mode = False
        self.subtitle_path = None
        self.subtitle_items = []
        self.subtitle_data = None
        self.subtitle_offset = [0.0, 0.0]
        self.subtitle_layout_key = None
        self.subtitle_drag_start = None
        self.subtitle_guides = None
        self.media_audio = None
        self.media_sr = 48000
        self.media_duration = 0.0
        self.media_position = 0.0
        self.media_playing = False
        self.media_started_at = 0.0
        self.media_start_position = 0.0
        self.media_has_video = False
        self.media_preview_source = None
        self.media_current_frame = None
        self.media_proc = None
        self.media_token = 0
        self.media_load_token = 0
        self.media_item_boxes = []
        self.media_canvas_rect = (0, 0, 1, 1)
        self.media_drag_index = None
        self.subtitle_offset = [0.0, 0.0]
        self.subtitle_layout_key = None
        self.subtitle_drag_start = None
        self.subtitle_drag_offset = None
        self.subtitle_guides = None
        self._build_ui()
        # Эти элементы создаются внутри _build_ui(), поэтому настраиваем их только после создания.
        self.mid_frame.configure(highlightbackground="#2e3440", highlightcolor="#2e3440", highlightthickness=2)
        self.rp.set_subtitle_active(False)
        self._update_preview()
        # Все превью звуков прогреваются в фоне — листание стрелками без задержки.
        threading.Thread(target=warm_sound_previews, daemon=True).start()
        # Надёжный опрос списка звуков: стрелки звучат и в закрытом, и в раскрытом списке.
        self.root.after(40, self._sound_focus_watcher)

    def _build_ui(self):
        outer = tk.Frame(self.root, bg="#13151a")
        outer.pack(fill="both", expand=True)
        self.main_canvas = tk.Canvas(outer, bg="#13151a", highlightthickness=0)
        main_scroll = tk.Scrollbar(outer, orient="vertical", command=self.main_canvas.yview)
        self.main_canvas.configure(yscrollcommand=main_scroll.set)
        main_scroll.pack(side="right", fill="y")
        self.main_canvas.pack(side="left", fill="both", expand=True)
        content = tk.Frame(self.main_canvas, bg="#13151a", width=1160, height=940)
        content.pack_propagate(False)
        self.main_window = self.main_canvas.create_window((0, 0), window=content, anchor="nw")
        self.main_canvas.configure(scrollregion=(0, 0, 1160, 940))
        self.main_canvas.bind_all("<MouseWheel>", self._on_workspace_wheel, add="+")
        left = tk.Frame(content, bg="#1c1f26")
        left.place(x=14, y=14, width=264, height=912)
        tk.Label(left, text="ШРИФТЫ (RU + EN)", bg="#1c1f26", fg="#94a3b8", font=("Arial", 10, "bold")).pack(anchor="w", padx=10, pady=(10, 2))
        self.picker = VisualFontPicker(left, self.fonts, self._set_font)
        self.picker.pack(fill="both", expand=True)
        mid = tk.Frame(content, bg="#181b22", highlightbackground="#2e3440", highlightthickness=2)
        self.mid_frame = mid
        mid.place(x=288, y=14, width=540, height=700)
        self.canvas = tk.Canvas(mid, bg="#0d0f12", highlightthickness=0, takefocus=True)
        self.canvas.place(x=6, y=6, width=524, height=684)
        self.canvas.bind("<Enter>", self._canvas_enter)
        self.canvas.bind("<Key>", self._on_key_type)
        self.canvas.bind("<Control-v>", self._paste_from_clipboard)
        self.canvas.bind("<Control-V>", self._paste_from_clipboard)
        editor_shortcuts = {
            "<Control-Insert>": self._copy_selection,
            "<Shift-Insert>": self._paste_from_clipboard,
            "<Shift-Delete>": self._cut_selection,
        }
        for sequence, handler in editor_shortcuts.items():
            self.canvas.bind(sequence, handler)
            self.root.bind_all(sequence, handler)
        self.root.bind_all("<Control-KeyPress>", self._layout_independent_shortcut, add="+")
        self.canvas.bind("<Button-1>", self._media_drag_start)
        self.canvas.bind("<B1-Motion>", self._media_drag_move)
        self.canvas.bind("<ButtonRelease-1>", self._media_drag_end)
        bot = tk.Frame(content, bg="#1c1f26")
        bot.place(x=288, y=724, width=540, height=92)
        self.play_btn = tk.Button(bot, text="▶ PLAY СО ЗВУКОМ", bg="#3b82f6", fg="white", font=("Arial", 10, "bold"), relief="flat", cursor="hand2", command=self.toggle_play)
        self.play_btn.place(x=12, y=12, width=195, height=38)
        tk.Button(bot, text="⚡ RANDOM", bg="#dc2626", fg="white", font=("Arial", 10, "bold"), relief="flat", cursor="hand2", command=self.randomize_all).place(x=218, y=12, width=120, height=38)
        self.save_btn = tk.Button(bot, text="СОХРАНИТЬ MOV (АЛЬФА)", bg="#10b981", fg="white", font=("Arial", 9, "bold"), relief="flat", cursor="hand2", command=self.save_video)
        self.save_btn.place(x=350, y=12, width=178, height=38)
        self.status = tk.Label(bot, text="Наведи курсор на экран и печатай · Ctrl+V — вставить", bg="#1c1f26", fg="#94a3b8", font=("Arial", 8))
        self.status.place(x=12, y=60)
        self.rp = RightControlPanel(content, self)
        self.rp.place(x=842, y=14, width=304, height=912)

    def _on_workspace_wheel(self, event):
        widget = self.root.winfo_containing(event.x_root, event.y_root)
        current = widget
        in_fonts = False
        while current is not None:
            if current == self.picker.canvas:
                in_fonts = True
                break
            parent_name = current.winfo_parent()
            if not parent_name:
                break
            try:
                current = current.nametowidget(parent_name)
            except Exception:
                break
        delta = int(-event.delta / 120)
        if in_fonts:
            self.picker.canvas.yview_scroll(delta, "units")
        else:
            self.main_canvas.yview_scroll(delta, "units")
        return "break"

    def open_auto_subtitles(self):
        self.status.configure(text="Автосубтитры теперь работают прямо на главном экране")

    def _choose_subtitle_media(self):
        path = filedialog.askopenfilename(parent=self.root,
            filetypes=[("Аудио и видео", "*.*")])
        if path:
            self._set_subtitle_media(path)

    def _on_subtitle_media_drop(self, event):
        try:
            paths = self.root.tk.splitlist(event.data)
            if paths:
                self._set_subtitle_media(paths[0])
        except Exception as exc:
            self.status.configure(text=f"Не удалось открыть файл: {exc}")

    def _set_subtitle_media(self, path):
        if not os.path.isfile(path):
            return
        self._stop_media()
        self.playing = False
        self.media_load_token += 1
        load_token = self.media_load_token
        self.subtitle_mode = True
        self.root.configure(bg="#102536")
        self.mid_frame.configure(highlightbackground="#38bdf8", highlightcolor="#38bdf8", highlightthickness=3)
        self.rp.set_subtitle_active(True)
        self.subtitle_path = path
        self.subtitle_items = []
        self.subtitle_data = None
        self.subtitle_offset = [0.0, 0.0]
        self.subtitle_layout_key = None
        self.subtitle_drag_start = None
        self.subtitle_drag_offset = None
        self.subtitle_guides = None
        self.media_audio = None
        self.media_position = 0.0
        self.media_current_frame = None
        self.canvas.place(x=6, y=6, width=524, height=684)
        self.rp.subtitle_file_label.configure(text=os.path.basename(path), fg="#e2e8f0")
        self.play_btn.configure(text="▶ PLAY")
        self.status.configure(text="Файл загружен. Автоматически распознаю речь…")
        self._render_subtitle_frame(None, 0.0)

        source = self.rp.subtitle_source_var.get()
        target = self.rp.subtitle_target_var.get()
        translate = self.rp.subtitle_translate_var.get()
        mode = self.rp.subtitle_mode_var.get()

        def progress(value, message):
            if load_token == self.media_load_token:
                self.root.after(0, lambda m=message: self.status.configure(text=m))

        def work():
            wav_path = None
            try:
                dimensions, has_video = probe_media(path)
                preview = load_video_preview(path) if has_video else None
                fd, wav_path = tempfile.mkstemp(prefix="typewriter_media_", suffix=".wav")
                os.close(fd)
                ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
                cmd = [ffmpeg, "-y", "-i", path, "-vn", "-ac", "2", "-ar", "48000",
                       "-c:a", "pcm_f32le", wav_path]
                result = subprocess.run(cmd, capture_output=True, text=True, errors="replace",
                                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
                if result.returncode != 0:
                    raise RuntimeError("Не удалось прочитать аудиодорожку.\n" + result.stderr[-1200:])
                audio, sr = sf.read(wav_path, dtype="float32", always_2d=True)
                if audio.size == 0:
                    raise RuntimeError("В выбранном файле не найдена аудиодорожка.")
                duration = len(audio) / float(sr)
                from subtitles_engine import WHISPER_LANGUAGES, LANGUAGES
                data = transcribe_media(path, "small",
                    WHISPER_LANGUAGES.get(source, "auto"),
                    LANGUAGES.get(target, "ru"), translate, progress)
                items = make_items(data, mode)
                self.root.after(0, self._subtitle_media_ready, load_token, path, dimensions,
                                has_video, preview, audio, sr, duration, data, items)
            except Exception as exc:
                self.root.after(0, self._subtitle_media_error, load_token, str(exc))
            finally:
                if wav_path:
                    try:
                        os.remove(wav_path)
                    except OSError:
                        pass

        threading.Thread(target=work, daemon=True).start()

    def _subtitle_media_ready(self, load_token, path, dimensions, has_video, preview,
                              audio, sr, duration, data, items):
        if load_token != self.media_load_token:
            return
        self.media_has_video = has_video
        self.media_preview_source = preview
        self.media_current_frame = preview
        self.media_audio = audio
        self.media_sr = sr
        self.media_duration = len(audio) / float(sr)
        self.media_audio = np.ascontiguousarray(audio, dtype=np.float32)
        self.media_position = 0.0
        self.subtitle_data = data
        self.subtitle_items = make_items(data, self.rp.subtitle_mode_var.get())
        self.subtitle_layout_key = None
        self.save_btn.configure(text="СОХРАНИТЬ MP4" if has_video else "СОХРАНИТЬ MOV (АЛЬФА)")
        self.status.configure(text=f"Готово: {len(items)} объектов · {self.media_duration:.1f} сек. Нажми PLAY")
        self._update_preview()

    def _on_subtitle_mode_change(self, event=None):
        if self.subtitle_mode and self.subtitle_data is not None:
            self.subtitle_items = make_items(self.subtitle_data, self.rp.subtitle_mode_var.get())
            self.subtitle_layout_key = None
            if self.media_playing:
                self.media_position = min(self.media_duration,
                    self.media_start_position + (time.perf_counter() - self.media_started_at))
            self._render_subtitle_frame(self.media_current_frame or self.media_preview_source,
                                        self.media_position)
            self.status.configure(text=f"Режим субтитров: {self.rp.subtitle_mode_var.get()}")

    def _on_subtitle_layout_change(self, event=None):
        if self.subtitle_mode and self.subtitle_data is not None:
            self.subtitle_items = make_items(self.subtitle_data, self.rp.subtitle_mode_var.get())
            self.subtitle_layout_key = None
            if self.media_playing:
                self.media_position = min(self.media_duration,
                    self.media_start_position + (time.perf_counter() - self.media_started_at))
            self._render_subtitle_frame(self.media_current_frame or self.media_preview_source,
                                        self.media_position)
        self.status.configure(text=f"Расположение: {self.rp.subtitle_layout_var.get()}")

    def _subtitle_media_error(self, load_token, message):
        if load_token != self.media_load_token:
            return
        self.status.configure(text="Ошибка обработки аудио / видео")
        messagebox.showerror("Автосубтитры", message, parent=self.root)

    def _render_subtitle_frame(self, frame, current_time):
        if not hasattr(self, "canvas") or not self.subtitle_mode:
            return
        cw = max(1, self.canvas.winfo_width())
        ch = max(1, self.canvas.winfo_height())
        image = Image.new("RGBA", (cw, ch), (9, 11, 15, 255))
        selected_size = self.rp.ratios.get(self.rp.ratio_var.get(), (1080, 1920))
        ratio_scale = min(cw / selected_size[0], ch / selected_size[1])
        pw = max(1, int(selected_size[0] * ratio_scale))
        ph = max(1, int(selected_size[1] * ratio_scale))
        x0, y0 = (cw - pw) // 2, (ch - ph) // 2
        if frame is not None:
            source = frame.convert("RGB")
            frame_scale = min(pw / max(1, source.width), ph / max(1, source.height))
            fw = max(1, int(source.width * frame_scale))
            fh = max(1, int(source.height * frame_scale))
            source = source.resize((fw, fh), Image.Resampling.LANCZOS)
            image.alpha_composite(source.convert("RGBA"), (x0 + (pw - fw) // 2,
                                                           y0 + (ph - fh) // 2))
        self.media_canvas_rect = (x0, y0, pw, ph)
        draw = ImageDraw.Draw(image, "RGBA")
        preview_scale = pw / max(1, selected_size[0])
        base_font_size = int(28 + self.rp.f_size.get() * 1.02)
        layout_name = self.rp.subtitle_layout_var.get()
        layout_key = (self.cur_font["path"], base_font_size, tuple(selected_size), len(self.subtitle_items),
                      self.rp.subtitle_mode_var.get(), layout_name)
        if self.subtitle_layout_key != layout_key:
            apply_subtitle_layout(self.subtitle_items, self.cur_font["path"], base_font_size, selected_size, layout_name)
            self.subtitle_layout_key = layout_key
        try:
            font_size = max(10, int(base_font_size * preview_scale))
            active_rows = max((int(item.get("layout_rows", 1)) for item in self.subtitle_items
                if float(item.get("start", 0.0)) <= current_time <=
                   max(float(item.get("end", 0.0)), float(item.get("visible_until", 0.0)))), default=1)
            if active_rows > 1:
                row_step = min(0.085, 0.80 / max(1, active_rows - 1))
                # Газетные плитки выше обычных букв — им нужен меньший кегль, чтобы полки не слипались.
                cap = 0.60 if self.rp.badge_var.get() == "Вырезки из газет (Ransom Note)" else 0.72
                font_size = min(font_size, max(10, int(ph * row_step * cap)))
            font = ImageFont.truetype(self.cur_font["path"], font_size)
        except Exception:
            font = ImageFont.load_default()
        text_color = (*self.text_col, 255)
        badge_alpha = int(255 * self.rp.b_alpha.get() / 100)
        stroke = max(0, int((self.rp.stroke_w.get() * 0.08) * pw / max(1, selected_size[0])))
        badge_enabled = self.rp.badge_var.get() != "Без плашки (Прозрачный фон)"
        self.media_item_boxes = []
        for index, item in enumerate(self.subtitle_items):
            start = float(item.get("start", 0.0))
            end = max(start + 0.03, float(item.get("end", start + 0.03)))
            visible_until = max(end, float(item.get("visible_until", end)))
            if current_time < start or current_time > visible_until:
                continue
            text = str(item.get("text", ""))
            if item.get("mode") == "Буквы по времени" and current_time < end:
                ratio = max(0.0, min(1.0, (current_time - start) / max(0.03, end - start)))
                count = max(1, min(len(text), int(np.ceil(len(text) * ratio))))
                text = text[:count]
            if not text:
                continue
            cx = x0 + int((float(item.get("x", 0.5)) + self.subtitle_offset[0]) * pw)
            cy = y0 + int((float(item.get("y", 0.83)) + self.subtitle_offset[1]) * ph)
            safe_width = max(20, pw - 2 * max(8, int(pw * 0.06)))
            item_font = font
            item_font_size = font_size
            if item.get("mode") == "Фраза (от 3 слов)":
                text = wrap_text_to_width(text, item_font, safe_width, draw)
            bbox = draw.multiline_textbbox((0, 0), text, font=item_font,
                                           spacing=max(2, item_font_size // 4), stroke_width=stroke)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            if tw > safe_width:
                fitted_size = max(10, int(item_font_size * safe_width / max(1, tw)))
                try:
                    item_font = ImageFont.truetype(self.cur_font["path"], fitted_size)
                    item_font_size = fitted_size
                    bbox = draw.multiline_textbbox((0, 0), text, font=item_font,
                                                   spacing=max(2, item_font_size // 4), stroke_width=stroke)
                    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
                except Exception:
                    pass
            safe_x = max(5, tw // 2 + stroke + 4)
            safe_y = max(5, th // 2 + stroke + 4)
            cx = max(x0 + safe_x, min(x0 + pw - safe_x, cx))
            cy = max(y0 + safe_y, min(y0 + ph - safe_y, cy))
            tx, ty = cx - tw // 2 - bbox[0], cy - th // 2 - bbox[1]
            bounds = (cx - tw // 2, cy - th // 2, cx + tw // 2, cy + th // 2)
            if self.rp.badge_var.get() == "Вырезки из газет (Ransom Note)":
                ransom_item = dict(item, x=cx / max(1, cw), y=cy / max(1, ch))
                render_subtitle_item(
                    draw, ransom_item, current_time, (cw, ch),
                    self.cur_font["path"], item_font_size, self.text_col,
                    self.badge_col, self.rp.b_alpha.get(), stroke, 6,
                    size_already_fitted=True
                )
            else:
                if badge_enabled and badge_alpha:
                    pad_x = max(3, int(pw / 100))
                    pad_y = max(2, int(ph / 180))
                    draw.rounded_rectangle((bounds[0] - pad_x, bounds[1] - pad_y,
                                            bounds[2] + pad_x, bounds[3] + pad_y),
                                           radius=max(2, int(ph / 100)),
                                           fill=(*self.badge_col, badge_alpha))
                draw.multiline_text((tx, ty), text, font=item_font, fill=text_color,
                                    spacing=max(2, item_font_size // 4), stroke_width=stroke,
                                    stroke_fill=(0, 0, 0, 255))
            self.media_item_boxes.append((index, (bounds[0] - 10, bounds[1] - 8,
                                                  bounds[2] + 10, bounds[3] + 8)))
        self.media_preview_tk = ImageTk.PhotoImage(image)
        self.canvas.delete("all")
        self.canvas.create_image(cw // 2, ch // 2, image=self.media_preview_tk, anchor="center")
        if self.subtitle_drag_start is not None and self.media_item_boxes:
            boxes = [entry[1] for entry in self.media_item_boxes]
            left = min(box[0] for box in boxes)
            top = min(box[1] for box in boxes)
            right = max(box[2] for box in boxes)
            bottom = max(box[3] for box in boxes)
            self.canvas.create_rectangle(left, top, right, bottom,
                outline="#ffffff", width=2, dash=(5, 3))
            self.canvas.create_line(x0 + pw/2, y0, x0 + pw/2, y0 + ph,
                fill="#64748b", dash=(3, 5), width=1)
            self.canvas.create_line(x0, y0 + ph/2, x0 + pw, y0 + ph/2,
                fill="#64748b", dash=(3, 5), width=1)
            safe_x, safe_y = x0 + pw*0.05, y0 + ph*0.05
            self.canvas.create_rectangle(safe_x, safe_y, x0 + pw*0.95, y0 + ph*0.95,
                outline="#475569", dash=(2, 5), width=1)
            if self.subtitle_guides:
                if self.subtitle_guides.get("x") is not None:
                    gx = self.subtitle_guides["x"]
                    self.canvas.create_line(gx, y0, gx, y0 + ph,
                        fill="#38bdf8", width=2)
                if self.subtitle_guides.get("y") is not None:
                    gy = self.subtitle_guides["y"]
                    self.canvas.create_line(x0, gy, x0 + pw, gy,
                        fill="#38bdf8", width=2)

    def _text_index_from_canvas(self, x, y):
        if not self.text_str:
            return 0
        cfg = self._get_cfg()
        origin_x, origin_y = self.preview_canvas_origin
        display_w, display_h = self.preview_image_size
        sx = display_w / max(1, cfg["w"])
        sy = display_h / max(1, cfg["h"])
        px = (x - origin_x) / max(0.001, sx)
        py = (y - origin_y) / max(0.001, sy)
        try:
            font = ImageFont.truetype(cfg["font_path"], max(8, cfg["font_size"]))
        except Exception:
            font = ImageFont.load_default()
        draw = ImageDraw.Draw(Image.new("RGBA", (2, 2)))
        lines = self.text_str.split("\n")
        widths, heights = [], []
        for line in lines:
            box = draw.textbbox((0, 0), line if line else " ", font=font)
            widths.append(box[2] - box[0])
            heights.append(max(1, int((box[3] - box[1]) * 1.28)))
        line_y = (cfg["h"] - sum(heights)) / 2
        offset = 0
        for index, line in enumerate(lines):
            if py <= line_y + heights[index] or index == len(lines) - 1:
                left = (cfg["w"] - widths[index]) / 2
                local_x = max(0.0, min(widths[index], px - left))
                best, best_distance = 0, float("inf")
                for pos in range(len(line) + 1):
                    distance = abs(draw.textlength(line[:pos], font=font) - local_x)
                    if distance < best_distance:
                        best, best_distance = pos, distance
                return offset + best
            offset += len(line) + 1
            line_y += heights[index]
        return len(self.text_str)

    def _media_drag_start(self, event):
        if not self.subtitle_mode:
            self.canvas.focus_set()
            self.cursor_idx = self._text_index_from_canvas(event.x, event.y)
            self.text_selecting = True
            self.selection_anchor = self.cursor_idx
            self._update_preview()
            return
        hit = any(bounds[0] <= event.x <= bounds[2] and
                  bounds[1] <= event.y <= bounds[3]
                  for _, bounds in reversed(self.media_item_boxes))
        if hit and self.subtitle_items:
            self.subtitle_drag_start = (event.x, event.y)
            self.subtitle_drag_offset = tuple(self.subtitle_offset)
            self.subtitle_guides = {}
            self.canvas.configure(cursor="fleur")
            self._render_subtitle_frame(self.media_current_frame or self.media_preview_source,
                                        self.media_position)

    def _media_drag_move(self, event):
        if not self.subtitle_mode:
            if self.text_selecting:
                self.cursor_idx = self._text_index_from_canvas(event.x, event.y)
                self._update_preview()
            return
        if self.subtitle_drag_start is None:
            return
        x0, y0, pw, ph = self.media_canvas_rect
        sx, sy = self.subtitle_drag_start
        base_x, base_y = self.subtitle_drag_offset
        self.subtitle_offset[0] = base_x + (event.x - sx) / max(1, pw)
        self.subtitle_offset[1] = base_y + (event.y - sy) / max(1, ph)
        self.subtitle_guides = {}
        self._render_subtitle_frame(self.media_current_frame or self.media_preview_source,
                                    self.media_position)
        if not self.media_item_boxes:
            return
        boxes = [entry[1] for entry in self.media_item_boxes]
        left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
        right, bottom = max(b[2] for b in boxes), max(b[3] for b in boxes)
        center_x, center_y = (left + right) / 2, (top + bottom) / 2
        safe_left, safe_right = x0 + pw*0.05, x0 + pw*0.95
        safe_top, safe_bottom = y0 + ph*0.05, y0 + ph*0.95
        threshold = 11
        clamp_x = 0.0
        clamp_y = 0.0
        if left < safe_left:
            clamp_x = safe_left - left
        elif right > safe_right:
            clamp_x = safe_right - right
        if top < safe_top:
            clamp_y = safe_top - top
        elif bottom > safe_bottom:
            clamp_y = safe_bottom - bottom
        if clamp_x or clamp_y:
            self.subtitle_offset[0] += clamp_x / max(1, pw)
            self.subtitle_offset[1] += clamp_y / max(1, ph)
            self._render_subtitle_frame(self.media_current_frame or self.media_preview_source,
                                        self.media_position)
            boxes = [entry[1] for entry in self.media_item_boxes]
            left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
            right, bottom = max(b[2] for b in boxes), max(b[3] for b in boxes)
            center_x, center_y = (left + right) / 2, (top + bottom) / 2
        x_candidates = [(center_x, x0 + pw/2), (left, safe_left), (right, safe_right)]
        y_candidates = [(center_y, y0 + ph/2), (top, safe_top), (bottom, safe_bottom)]
        best_x = min(x_candidates, key=lambda pair: abs(pair[0]-pair[1]))
        best_y = min(y_candidates, key=lambda pair: abs(pair[0]-pair[1]))
        if abs(best_x[0] - best_x[1]) <= threshold:
            self.subtitle_offset[0] += (best_x[1] - best_x[0]) / max(1, pw)
            self.subtitle_guides["x"] = best_x[1]
        if abs(best_y[0] - best_y[1]) <= threshold:
            self.subtitle_offset[1] += (best_y[1] - best_y[0]) / max(1, ph)
            self.subtitle_guides["y"] = best_y[1]
        self._render_subtitle_frame(self.media_current_frame or self.media_preview_source,
                                    self.media_position)

    def _media_drag_end(self, event):
        self.media_drag_index = None
        self.text_selecting = False
        if self.subtitle_drag_start is not None:
            self.subtitle_drag_start = None
            self.subtitle_drag_offset = None
            self.subtitle_guides = None
            self.canvas.configure(cursor="arrow")
            self._render_subtitle_frame(self.media_current_frame or self.media_preview_source,
                                        self.media_position)

    def _toggle_media_play(self):
        if not self.subtitle_items or self.media_audio is None:
            self.status.configure(text="Дождись завершения распознавания речи")
            return
        if self.media_playing:
            self.media_position = min(self.media_duration,
                self.media_start_position + (time.perf_counter() - self.media_started_at))
            self.media_playing = False
            self.media_token += 1
            if self.media_proc is not None:
                try:
                    self.media_proc.terminate()
                except Exception:
                    pass
                self.media_proc = None
            sd.stop()
            self.play_btn.configure(text="▶ PLAY")
            self._render_subtitle_frame(self.media_current_frame or self.media_preview_source,
                                        self.media_position)
            return

        if self.media_position >= self.media_duration:
            self.media_position = 0.0
        start_at = self.media_position
        audio = self.media_audio[int(start_at * self.media_sr):].copy()
        if not self.rp.subtitle_mute_var.get():
            events = []
            for item in self.subtitle_items:
                word = str(item.get("text", ""))
                start = float(item.get("start", 0.0))
                end = max(start + 0.04, float(item.get("end", start + 0.04)))
                for char_index, char in enumerate(word):
                    events.append((start + (end - start) * char_index / max(1, len(word)), char))
            cfg = self._get_cfg()
            keyboard = build_synced_audio(events, self.media_duration, cfg["sound_idx"],
                                          cfg["custom_wav"], sr=self.media_sr)
            keyboard = keyboard[int(start_at * self.media_sr):int(start_at * self.media_sr) + len(audio)]
            if len(keyboard) < len(audio):
                keyboard = np.pad(keyboard, ((0, len(audio) - len(keyboard)), (0, 0)))
            if len(keyboard) == len(audio):
                audio = np.clip(audio + keyboard * 0.65, -1.0, 1.0)
        self.media_start_position = start_at
        self.media_started_at = time.perf_counter()
        self.media_playing = True
        self.media_token += 1
        token = self.media_token
        self.play_btn.configure(text="■ ПАУЗА")
        sd.stop()
        sd.play(audio, self.media_sr, blocking=False, loop=False)
        self.root.after(30, lambda: self._media_playback_watchdog(token))
        if self.media_has_video:
            selected_size = self.rp.ratios.get(self.rp.ratio_var.get(), (1080, 1920))
            preview_scale = min(480 / selected_size[0], 580 / selected_size[1])
            preview_w = max(1, int(selected_size[0] * preview_scale))
            preview_h = max(1, int(selected_size[1] * preview_scale))
            threading.Thread(target=self._media_video_worker,
                             args=(token, start_at, preview_w, preview_h), daemon=True).start()
        else:
            pass

    def _media_playback_watchdog(self, token):
        if token != self.media_token or not self.media_playing:
            return
        current = self.media_start_position + (time.perf_counter() - self.media_started_at)
        if current >= self.media_duration:
            self._media_playback_finished(token)
            return
        self.media_position = current
        self.status.configure(text=f"Воспроизведение: {current:.1f} / {self.media_duration:.1f} сек.")
        self._render_subtitle_frame(self.media_current_frame if self.media_has_video else None,
                                    current)
        self.root.after(30, lambda: self._media_playback_watchdog(token))

    def _media_audio_tick(self, token):
        if token != self.media_token or not self.media_playing:
            return
        current = self.media_start_position + (time.perf_counter() - self.media_started_at)
        if current >= self.media_duration:
            self._media_playback_finished(token)
            return
        self.media_position = current
        self.status.configure(text=f"Воспроизведение: {current:.1f} / {self.media_duration:.1f} сек.")
        self._render_subtitle_frame(None, current)
        self.root.after(30, lambda: self._media_audio_tick(token))

    def _media_video_worker(self, token, start_at, preview_w, preview_h):
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        vf = (f"fps=30,scale={preview_w}:{preview_h}:force_original_aspect_ratio=decrease,"
              f"pad={preview_w}:{preview_h}:(ow-iw)/2:(oh-ih)/2")
        cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-ss", str(start_at),
               "-re", "-i", self.subtitle_path, "-an", "-vf", vf,
               "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
        proc = None
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    bufsize=10**7,
                                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            if token != self.media_token or not self.media_playing:
                proc.terminate()
                return
            self.media_proc = proc
            frame_size = preview_w * preview_h * 3
            frame_index = 0
            while token == self.media_token and self.media_playing:
                raw = proc.stdout.read(frame_size)
                if len(raw) != frame_size:
                    break
                frame = Image.frombytes("RGB", (preview_w, preview_h), raw)
                current = start_at + frame_index / 30.0
                self.root.after(0, lambda f=frame, t=current: self._media_video_tick(token, f, t))
                frame_index += 1
                if current >= self.media_duration:
                    break
        except Exception as exc:
            message = str(exc)
            self.root.after(0, lambda msg=message: self.status.configure(text=f"Ошибка видеоплеера: {msg}"))
        finally:
            try:
                if proc is not None and proc.poll() is None:
                    proc.terminate()
            except Exception:
                pass
            if proc is not None and self.media_proc is proc:
                self.media_proc = None

    def _media_video_tick(self, token, frame, current):
        if token != self.media_token or not self.media_playing:
            return
        current = self.media_start_position + (time.perf_counter() - self.media_started_at)
        self.media_position = min(current, self.media_duration)
        self.media_current_frame = frame

    def _media_playback_finished(self, token):
        if token != self.media_token:
            return
        self.media_playing = False
        self.media_position = self.media_duration
        sd.stop()
        self.media_proc = None
        self.play_btn.configure(text="▶ PLAY")
        self._render_subtitle_frame(self.media_current_frame or self.media_preview_source,
                                    self.media_position)

    def _stop_media(self):
        self.media_playing = False
        self.media_token += 1
        self.media_load_token += 1
        if self.media_proc is not None:
            try:
                self.media_proc.terminate()
            except Exception:
                pass
            self.media_proc = None
        sd.stop()

    def _save_subtitles(self):
        if not self.subtitle_path or not self.subtitle_items or not self.subtitle_data:
            self.status.configure(text="Сначала дождись распознавания субтитров")
            return
        ext = ".mp4" if self.media_has_video else ".mov"
        types = [("MP4 с видео и субтитрами", "*.mp4")] if self.media_has_video else [("MOV с прозрачным фоном", "*.mov")]
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=ext, filetypes=types)
        if not path:
            return
        style = {"font_path": self.cur_font["path"], "font_size": int(28 + self.rp.f_size.get() * 1.02),
                 "text_color": self.text_col, "badge_color": self.badge_col,
                 "badge_alpha": int(self.rp.b_alpha.get()), "stroke": int(round(self.rp.stroke_w.get() * 0.08)),
                 "badge_idx": BADGE_STYLES.index(self.rp.badge_var.get())}
        items = [dict(item) for item in self.subtitle_items]
        output_size = self.rp.ratios.get(self.rp.ratio_var.get(), (1080, 1920))
        apply_subtitle_layout(items, self.cur_font["path"], style["font_size"], output_size,
                              self.rp.subtitle_layout_var.get())
        for item in items:
            item["x"] = max(0.03, min(0.97, float(item.get("x", 0.5)) + self.subtitle_offset[0]))
            item["y"] = max(0.03, min(0.97, float(item.get("y", 0.82)) + self.subtitle_offset[1]))
        keyboard_audio = None
        if not self.rp.subtitle_mute_var.get():
            events = []
            for item in items:
                word = str(item.get("text", ""))
                start = float(item.get("start", 0.0))
                end = max(start + 0.04, float(item.get("end", start + 0.04)))
                for char_index, char in enumerate(word):
                    events.append((start + (end - start) * char_index / max(1, len(word)), char))
            cfg = self._get_cfg()
            keyboard_audio = build_synced_audio(events, self.media_duration, cfg["sound_idx"],
                                                 cfg["custom_wav"], sr=48000) * 0.65
        self.save_btn.configure(state="disabled", text="РЕНДЕР СУБТИТРОВ…")
        def work():
            try:
                export_subtitles(self.subtitle_path, path, items, self.media_duration, style,
                                 lambda p, m: self.root.after(0, lambda: self.status.configure(text=m)),
                                 output_size=output_size, keyboard_audio=keyboard_audio)
                self.root.after(0, lambda: self.save_btn.configure(state="normal", text=("СОХРАНИТЬ MP4" if self.media_has_video else "СОХРАНИТЬ MOV (АЛЬФА)")))
                self.root.after(0, lambda: self.status.configure(text="Сохранено: " + os.path.basename(path)))
            except Exception as exc:
                self.root.after(0, lambda: self.save_btn.configure(state="normal", text=("СОХРАНИТЬ MP4" if self.media_has_video else "СОХРАНИТЬ MOV (АЛЬФА)")))
                self.root.after(0, lambda: messagebox.showerror("Экспорт субтитров", str(exc), parent=self.root))

        threading.Thread(target=work, daemon=True).start()

    def _canvas_enter(self, event=None):
        if not self.subtitle_mode:
            self.canvas.focus_set()

    def _clear_subtitle_media(self):
        self._stop_media()
        self.playing = False
        self.subtitle_mode = False
        self.root.configure(bg="#13151a")
        self.mid_frame.configure(highlightbackground="#2e3440", highlightcolor="#2e3440", highlightthickness=2)
        self.rp.set_subtitle_active(False)
        self.subtitle_path = None
        self.subtitle_items = []
        self.subtitle_data = None
        self.subtitle_offset = [0.0, 0.0]
        self.subtitle_drag_start = None
        self.subtitle_drag_offset = None
        self.subtitle_guides = None
        self.media_audio = None
        self.media_preview_source = None
        self.media_current_frame = None
        self.media_position = 0.0
        self.canvas.place(x=6, y=6, width=524, height=684)
        self.play_btn.configure(text="▶ PLAY СО ЗВУКОМ")
        self.save_btn.configure(text="СОХРАНИТЬ MOV (АЛЬФА)")
        self.rp.subtitle_file_label.configure(text="или перетащи файл сюда", fg="#94a3b8")
        self.status.configure(text="Режим обычной печати")
        self.canvas.focus_set()
        self._update_preview()

    def _set_font(self, f_info):
        self.cur_font, self.ransom_seed = f_info, random.randint(1, 9999999)
        self.status.configure(text=f"Шрифт: {f_info['name']}"); self._update_preview()

    def _pick_tcol(self):
        c = colorchooser.askcolor(color=self._hex_color(self.text_col), parent=self.root)[0]
        if c:
            self.text_col = tuple(map(int, c))
            if hasattr(self.rp, "text_color_swatch"):
                self.rp.text_color_swatch.configure(bg=self._hex_color(self.text_col))
            self._update_preview()

    def _pick_bcol(self):
        c = colorchooser.askcolor(color=self._hex_color(self.badge_col), parent=self.root)[0]
        if c:
            self.badge_col = tuple(map(int, c))
            if hasattr(self.rp, "badge_color_swatch"):
                self.rp.badge_color_swatch.configure(bg=self._hex_color(self.badge_col))
            self._update_preview()

    def _hex_color(self, rgb):
        return "#%02x%02x%02x" % tuple(rgb)

    def _begin_sound_navigation(self, event=None):
        self._sound_keyboard_navigation = True

    def _begin_sound_mouse(self, event=None):
        self._sound_keyboard_navigation = False

    def _on_snd_change(self, e=None):
        if self._sound_keyboard_navigation:
            self._preview_selected_sound()
        else:
            self._commit_snd_selection()

    def _on_sound_key_release(self, event=None):
        if event is not None and getattr(event, "keysym", "") not in ("Up", "Down", "Home", "End", "Prior", "Next"):
            return
        self._sound_keyboard_navigation = True
        self._preview_selected_sound()

    def _on_sound_browse(self, event=None):
        self._sound_keyboard_navigation = True
        try:
            idx = event.widget.index("active")
            if isinstance(idx, int) and 0 <= idx < len(SOUND_PROFILES):
                self.rp.snd_var.set(SOUND_PROFILES[idx])
        except Exception:
            pass
        self._preview_selected_sound()

    def _sound_focus_watcher(self):
        # Tk по-разному шлёт события стрелок в закрытом и раскрытом списке.
        # Опрос значения раз в 40 мс ловит листание в ЛЮБОМ состоянии — звук без задержки.
        try:
            widget = self.root.focus_get()
            box = self.rp.sound_box
            popdown = str(box) + ".popdown"
            path = str(widget) if widget is not None else ""
            if path == str(box) or path.startswith(popdown):
                value = self.rp.snd_var.get()
                if value != self._watched_sound_value:
                    self._watched_sound_value = value
                    if self._sound_keyboard_navigation:
                        self._preview_selected_sound()
            else:
                self._watched_sound_value = self.rp.snd_var.get()
        except Exception:
            pass
        self.root.after(40, self._sound_focus_watcher)

    def _commit_snd_selection(self, event=None):
        # Enter — только фиксация. Звук уже прозвучал при листании, повтор не нужен.
        self._sound_keyboard_navigation = False
        self.selected_sound_profile = self.rp.snd_var.get()
        self.custom_sound_active = False
        self.rp.custom_sound_label.configure(text="Не выбран — используй кнопку или перетащи файл")
        self.status.configure(text=f"Звук: {self.selected_sound_profile}")
        return "break"

    def _preview_selected_sound(self, event=None):
        if not hasattr(self, "rp") or self.playing or self.media_playing:
            return
        try:
            index = SOUND_PROFILES.index(self.rp.snd_var.get())
            now = time.perf_counter()
            if self._last_preview_key and self._last_preview_key[0] == index and now - self._last_preview_key[1] < 0.12:
                return
            self._last_preview_key = (index, now)
            sample = preview_profile(index, sr=48000)
            if sample is not None and len(sample):
                sd.stop()
                sd.play(sample, 48000, blocking=False)
        except Exception:
            pass

    def _set_custom_sound(self, path):
        if not path or not os.path.isfile(path):
            return
        self.custom_wav = path
        self.custom_sound_active = True
        name = os.path.basename(path)
        self.rp.custom_sound_label.configure(text=f"Загружен: {name}")
        self.status.configure(text=f"Активен твой звук: {name}")

    def _choose_custom_sound(self):
        path = filedialog.askopenfilename(filetypes=[("Любой аудиофайл", "*.*")])
        if path:
            self._set_custom_sound(path)

    def _on_custom_sound_drop(self, event):
        try:
            paths = self.root.tk.splitlist(event.data)
            if paths:
                self._set_custom_sound(paths[0])
        except Exception as exc:
            self.status.configure(text=f"Не удалось принять файл: {exc}")

    def _move_vert(self, delta):
        lines, acc, r, c = self.text_str.split("\n"), 0, 0, 0
        for i, ln in enumerate(lines):
            if acc + len(ln) >= self.cursor_idx: r, c = i, self.cursor_idx - acc; break
            acc += len(ln) + 1
        nr = max(0, min(len(lines) - 1, r + delta))
        self.cursor_idx = sum(len(lines[i]) + 1 for i in range(nr)) + min(len(lines[nr]), c)

    def _selection_range(self):
        if self.selection_anchor is None or self.selection_anchor == self.cursor_idx:
            return None
        return tuple(sorted((self.selection_anchor, self.cursor_idx)))

    def _record_undo(self):
        state = (self.text_str, self.cursor_idx, self.selection_anchor)
        if not self.undo_stack or self.undo_stack[-1] != state:
            self.undo_stack.append(state)
            if len(self.undo_stack) > 100:
                self.undo_stack.pop(0)
        self.redo_stack.clear()

    def _replace_selection(self, value):
        self._record_undo()
        selected = self._selection_range()
        start, end = selected if selected else (self.cursor_idx, self.cursor_idx)
        self.text_str = self.text_str[:start] + value + self.text_str[end:]
        self.cursor_idx = start + len(value)
        self.selection_anchor = None
        if not self.text_str:
            self.ransom_seed = random.randint(1, 9999999)
        self._update_preview()

    def _layout_independent_shortcut(self, event):
        """Handle Ctrl letter shortcuts regardless of active keyboard layout."""
        if self.playing or self.subtitle_mode:
            return "break"
        vk_map = {
            65: self._select_all,   # A / Ф
            67: self._copy_selection, # C / С
            86: self._paste_from_clipboard, # V / М
            88: self._cut_selection, # X / Ч
            90: self._undo,         # Z / Я
            89: self._redo,         # Y / Н
        }
        handler = vk_map.get(getattr(event, "keycode", None))
        if handler is None:
            keysym_map = {
                "a": self._select_all, "ф": self._select_all,
                "c": self._copy_selection, "с": self._copy_selection,
                "v": self._paste_from_clipboard, "м": self._paste_from_clipboard,
                "x": self._cut_selection, "ч": self._cut_selection,
                "z": self._undo, "я": self._undo,
                "y": self._redo, "н": self._redo,
            }
            handler = keysym_map.get(str(getattr(event, "keysym", "")).lower())
        if handler is None:
            return None
        return handler(event)

    def _copy_selection(self, event=None):
        selected = self._selection_range()
        if selected and not self.subtitle_mode:
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(self.text_str[selected[0]:selected[1]])
            except Exception:
                pass
        return "break"

    def _cut_selection(self, event=None):
        if self._selection_range() and not self.subtitle_mode and not self.playing:
            self._copy_selection()
            self._replace_selection("")
        return "break"

    def _select_all(self, event=None):
        if not self.subtitle_mode and not self.playing and self.text_str:
            self.selection_anchor = 0
            self.cursor_idx = len(self.text_str)
            self._update_preview()
        return "break"

    def _undo(self, event=None):
        if self.undo_stack and not self.subtitle_mode and not self.playing:
            self.redo_stack.append((self.text_str, self.cursor_idx, self.selection_anchor))
            self.text_str, self.cursor_idx, self.selection_anchor = self.undo_stack.pop()
            self._update_preview()
        return "break"

    def _redo(self, event=None):
        if self.redo_stack and not self.subtitle_mode and not self.playing:
            self.undo_stack.append((self.text_str, self.cursor_idx, self.selection_anchor))
            self.text_str, self.cursor_idx, self.selection_anchor = self.redo_stack.pop()
            self._update_preview()
        return "break"

    def _on_key_type(self, e):
        if self.playing or self.subtitle_mode:
            return
        ks = e.keysym
        shift = bool(e.state & 0x0001)
        selected = self._selection_range()
        control = bool(e.state & 0x0004)
        if control and ks in ("Left", "Right"):
            if shift and self.selection_anchor is None:
                self.selection_anchor = self.cursor_idx
            if ks == "Left":
                pos = self.cursor_idx
                while pos > 0 and self.text_str[pos - 1].isspace():
                    pos -= 1
                while pos > 0 and not self.text_str[pos - 1].isspace():
                    pos -= 1
                self.cursor_idx = pos
            else:
                pos = self.cursor_idx
                while pos < len(self.text_str) and not self.text_str[pos].isspace():
                    pos += 1
                while pos < len(self.text_str) and self.text_str[pos].isspace():
                    pos += 1
                self.cursor_idx = pos
            if not shift:
                self.selection_anchor = None
            self._update_preview()
            return "break"
        if control and ks in ("Home", "End"):
            if shift and self.selection_anchor is None:
                self.selection_anchor = self.cursor_idx
            self.cursor_idx = 0 if ks == "Home" else len(self.text_str)
            if not shift:
                self.selection_anchor = None
            self._update_preview()
            return "break"
        if control and ks == "BackSpace":
            if selected:
                self._replace_selection("")
            elif self.cursor_idx > 0:
                pos = self.cursor_idx
                while pos > 0 and self.text_str[pos - 1].isspace():
                    pos -= 1
                while pos > 0 and not self.text_str[pos - 1].isspace():
                    pos -= 1
                self.selection_anchor = pos
                self._replace_selection("")
            return "break"
        if control and ks == "Delete":
            if selected:
                self._replace_selection("")
            elif self.cursor_idx < len(self.text_str):
                pos = self.cursor_idx
                while pos < len(self.text_str) and not self.text_str[pos].isspace():
                    pos += 1
                while pos < len(self.text_str) and self.text_str[pos].isspace():
                    pos += 1
                self.selection_anchor = pos
                self._replace_selection("")
            return "break"
        if ks in ("Left", "Right", "Up", "Down", "Home", "End"):
            if shift and self.selection_anchor is None:
                self.selection_anchor = self.cursor_idx
            elif not shift and selected:
                self.cursor_idx = selected[0] if ks in ("Left", "Home") else selected[1]
                self.selection_anchor = None
                if ks in ("Left", "Right"):
                    self._update_preview()
                    return "break"
            if ks == "Left":
                self.cursor_idx = max(0, self.cursor_idx - 1)
            elif ks == "Right":
                self.cursor_idx = min(len(self.text_str), self.cursor_idx + 1)
            elif ks == "Up":
                self._move_vert(-1)
            elif ks == "Down":
                self._move_vert(1)
            elif ks == "Home":
                nl = self.text_str.rfind("\n", 0, self.cursor_idx)
                self.cursor_idx = 0 if nl == -1 else nl + 1
            elif ks == "End":
                nl = self.text_str.find("\n", self.cursor_idx)
                self.cursor_idx = len(self.text_str) if nl == -1 else nl
            if not shift:
                self.selection_anchor = None
            self._update_preview()
            return "break"
        if ks == "BackSpace":
            if selected:
                self._replace_selection("")
            elif self.cursor_idx > 0:
                self.selection_anchor = self.cursor_idx - 1
                self._replace_selection("")
            return "break"
        if ks == "Delete":
            if selected:
                self._replace_selection("")
            elif self.cursor_idx < len(self.text_str):
                self.selection_anchor = self.cursor_idx + 1
                self._replace_selection("")
            return "break"
        if ks == "Return":
            self._replace_selection("\n")
            return "break"
        if e.char and ord(e.char) >= 32 and not (e.state & 0x0004):
            self._replace_selection(e.char)
            return "break"
        return

    def _paste_from_clipboard(self, event=None):
        if self.subtitle_mode or self.playing:
            return "break"
        try:
            pasted = self.root.clipboard_get()
        except Exception:
            return "break"
        if pasted:
            self._replace_selection(pasted)
        return "break"

    def randomize_all(self):
        was_typing = self.playing
        was_media_playing = self.media_playing
        if was_typing:
            self.playing = False
            sd.stop()
        if was_media_playing:
            self._toggle_media_play()

        self.ransom_seed = random.randint(1, 9999999)
        self.custom_sound_active = False
        self.rp.custom_sound_label.configure(text="Не выбран — используй кнопку или перетащи файл")
        self.cur_font = random.choice(self.fonts)
        self.rp.badge_var.set(random.choice(BADGE_STYLES))
        self.rp.snd_var.set(random.choice(SOUND_PROFILES))
        self.selected_sound_profile = self.rp.snd_var.get()
        self.rp.speed_sl.set(random.randint(35, 85))
        self.text_col = random.choice([(255, 255, 255), (255, 230, 0), (56, 189, 248)])
        self.badge_col = random.choice([(220, 38, 38), (15, 23, 42), (37, 99, 235), (124, 58, 237), (16, 185, 129)])
        self.rp.text_color_swatch.configure(bg=self._hex_color(self.text_col))
        self.rp.badge_color_swatch.configure(bg=self._hex_color(self.badge_col))
        self.status.configure(text=f"Рандом #{self.ransom_seed % 1000}: {self.rp.badge_var.get()} · {self.rp.snd_var.get()}")
        self._update_preview()

        if self.subtitle_mode:
            if was_media_playing:
                self._toggle_media_play()
            return
        self.playing = False
        self.toggle_play()

    def _get_cfg(self):
        w, h = self.rp.ratios.get(self.rp.ratio_var.get(), (1080, 1920))
        return {"w": w, "h": h, "font_path": self.cur_font["path"], "font_size": int(28 + self.rp.f_size.get() * 1.02), "text_col": self.text_col, "badge_idx": BADGE_STYLES.index(self.rp.badge_var.get()), "badge_col": self.badge_col, "badge_alpha": self.rp.b_alpha.get(), "stroke": int(round(self.rp.stroke_w.get() * 0.08)), "speed": self.rp.speed_sl.get(), "humanize": self.rp.hum_var.get(), "sound_idx": len(SOUND_PROFILES) if self.custom_sound_active and self.custom_wav else SOUND_PROFILES.index(self.selected_sound_profile), "custom_wav": self.custom_wav, "seed": self.ransom_seed}

    def _update_preview(self, vis_txt=None, c_pos=None, cursor=True):
        if self.subtitle_mode:
            self._render_subtitle_frame(self.media_current_frame or self.media_preview_source,
                                        self.media_position)
            return
        cfg = self._get_cfg()
        im = render_frame_2x(cfg["w"], cfg["h"], self.text_str if vis_txt is None else vis_txt, self.cursor_idx if c_pos is None else c_pos, cursor, cfg["font_path"], cfg["font_size"], cfg["text_col"], cfg["badge_idx"], cfg["badge_col"], cfg["badge_alpha"], cfg["stroke"], seed=cfg["seed"])
        selection = self._selection_range() if vis_txt is None else None
        if selection and self.rp.badge_var.get() != "Вырезки из газет (Ransom Note)":
            overlay = Image.new("RGBA", im.size, (0, 0, 0, 0))
            od = ImageDraw.Draw(overlay, "RGBA")
            try:
                sfnt = ImageFont.truetype(cfg["font_path"], max(16, cfg["font_size"] * 2))
            except Exception:
                sfnt = ImageFont.load_default()
            lines = self.text_str.split("\n")
            heights, widths = [], []
            for line in lines:
                bb = od.textbbox((0, 0), line if line else " ", font=sfnt)
                widths.append(bb[2] - bb[0]); heights.append(int((bb[3] - bb[1]) * 1.28))
            cy = (cfg["h"] * 2 - sum(heights)) // 2
            offset = 0
            for i, line in enumerate(lines):
                a, b = max(selection[0], offset), min(selection[1], offset + len(line))
                if b > a:
                    prefix, chosen = line[:a-offset], line[a-offset:b-offset]
                    xbase = (cfg["w"] * 2 - widths[i]) // 2
                    x1 = xbase + od.textlength(prefix, font=sfnt)
                    x2 = x1 + od.textlength(chosen, font=sfnt)
                    y1, y2 = cy - int(cfg["font_size"] * .12), cy + heights[i] - int(cfg["font_size"] * .12)
                    od.rounded_rectangle((int(x1/2), int(y1/2), int(x2/2), int(y2/2)), radius=4, fill=(59,130,246,105))
                cy += heights[i]; offset += len(line) + 1
            im = Image.alpha_composite(im, overlay)
        im.thumbnail((480, 640), Image.Resampling.BILINEAR)
        self.preview_image_size = im.size
        self.preview_canvas_origin = ((max(1, self.canvas.winfo_width()) - im.width) // 2,
                                      (max(1, self.canvas.winfo_height()) - im.height) // 2)
        self.tk_img = ImageTk.PhotoImage(Image.alpha_composite(Image.new("RGBA", im.size, (26, 30, 38, 255)), im))
        cw = max(1, self.canvas.winfo_width())
        ch = max(1, self.canvas.winfo_height())
        self.canvas.delete("all")
        self.canvas.create_image(cw // 2, ch // 2, image=self.tk_img, anchor="center")

    def toggle_play(self):
        if self.subtitle_mode:
            self._toggle_media_play()
            return
        if self.playing: self.playing = False; sd.stop(); self.play_btn.configure(text="▶ PLAY СО ЗВУКОМ"); self._update_preview(); return
        if not self.text_str.strip():
            self.status.configure(text="Сначала введи или вставь текст для печати")
            return
        self.selection_anchor = None
        cfg, txt = self._get_cfg(), self.text_str
        events, total_dur = build_typing_timeline(txt, cfg["speed"], cfg["humanize"])
        audio = build_synced_audio(events, total_dur, cfg["sound_idx"], cfg["custom_wav"], sr=48000)
        self.playing = True; self.play_btn.configure(text="■ СТОП"); sd.play(audio, 48000, blocking=False, loop=False); t0 = time.perf_counter()
        def step():
            if not self.playing: return
            el = time.perf_counter() - t0
            if el >= total_dur: self.playing = False; self.play_btn.configure(text="▶ PLAY СО ЗВУКОМ"); self._update_preview(); return
            cnt = sum(1 for ev_t, _ in events if ev_t <= el)
            self._update_preview(txt[:cnt], cnt, cursor=(int(el * 2.5) % 2 == 0)); self.root.after(30, step)
        step()

    def save_video(self):
        if self.subtitle_mode:
            self._save_subtitles()
            return
        p = filedialog.asksaveasfilename(defaultextension=".mov", filetypes=[("MOV ProRes 4444 (Прозрачный + Звук)", "*.mov"), ("WebM (Прозрачный + Звук)", "*.webm")])
        if not p: return
        if not self.text_str.strip():
            self.status.configure(text="Сначала введи или вставь текст для сохранения")
            return
        cfg, txt = self._get_cfg(), self.text_str
        self.save_btn.configure(state="disabled", text="РЕНДЕР...")
        threading.Thread(target=lambda: (export_transparent_video(p, cfg["w"], cfg["h"], txt, cfg), self.root.after(0, lambda: self.save_btn.configure(state="normal", text="СОХРАНИТЬ MOV (АЛЬФА)"))), daemon=True).start()

if __name__ == "__main__":
    root = TkinterDnD.Tk(); TypewriterProApp(root); root.mainloop()
