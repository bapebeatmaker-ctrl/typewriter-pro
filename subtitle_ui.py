import os
import threading
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, filedialog, colorchooser, messagebox
from tkinterdnd2 import DND_FILES
from PIL import Image, ImageTk
from subtitles_engine import LANGUAGES, WHISPER_LANGUAGES, transcribe_media, make_items, export_subtitles, probe_media, load_video_preview

SOURCE_LANGUAGES = dict(WHISPER_LANGUAGES)
TARGET_LANGUAGES = dict(LANGUAGES)
TARGET_LANGUAGES.pop("Автоопределение", None)
try:
    from faster_whisper.tokenizer import LANGUAGES as FASTER_LANGUAGES
    for code, name in FASTER_LANGUAGES.items():
        SOURCE_LANGUAGES.setdefault(name.title(), code)
except Exception:
    pass
try:
    from deep_translator import GoogleTranslator
    for name, code in GoogleTranslator().get_supported_languages(as_dict=True).items():
        TARGET_LANGUAGES.setdefault(name.title(), code)
except Exception:
    pass

class AutoSubtitleWindow(tk.Toplevel):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.title("TYPEWRITER PRO — АВТОСУБТИТРЫ")
        self.geometry("1240x820")
        self.minsize(1080, 720)
        self.configure(bg="#13151a")
        self.path = None
        self.data = None
        self.items = []
        self.selected = None
        self.drag_data = None
        self.text_color = (255, 255, 255)
        self.badge_color = (15, 23, 42)
        self.preview_dimensions = (16, 9)
        self.preview_source = None
        self._build()
        self.drop_target_register(DND_FILES)
        self.dnd_bind("<<Drop>>", self._drop_file)

    def _label(self, parent, text):
        tk.Label(parent, text=text, bg="#1c1f26", fg="#94a3b8",
                 font=("Arial", 9, "bold")).pack(anchor="w", padx=10, pady=(8, 3))

    def _build(self):
        top = tk.Frame(self, bg="#1c1f26")
        top.pack(fill="x", padx=12, pady=10)
        tk.Label(top, text="АВТОСУБТИТРЫ", bg="#1c1f26", fg="white",
                 font=("Arial", 14, "bold")).pack(side="left", padx=12)
        tk.Button(top, text="＋ ВЫБРАТЬ АУДИО / ВИДЕО", command=self._choose,
                  bg="#2563eb", fg="white", relief="flat", padx=12, pady=7).pack(side="right", padx=8, pady=6)
        self.file_label = tk.Label(top, text="Перетащи сюда файл или нажми «Выбрать»",
                                   bg="#1c1f26", fg="#94a3b8", font=("Arial", 9))
        self.file_label.pack(side="right", padx=12)

        body = tk.Frame(self, bg="#13151a")
        body.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        left = tk.Frame(body, bg="#1c1f26", width=290)
        left.pack(side="left", fill="y", padx=(0, 10))
        left.pack_propagate(False)

        self._label(left, "ЯЗЫК РЕЧИ")
        self.source_var = tk.StringVar(value="Автоопределение")
        ttk.Combobox(left, textvariable=self.source_var, values=list(SOURCE_LANGUAGES),
                     state="readonly").pack(fill="x", padx=10)
        self._label(left, "ПЕРЕВЕСТИ СУБТИТРЫ НА")
        self.translate_var = tk.BooleanVar(value=True)
        tk.Checkbutton(left, text="Включить перевод", variable=self.translate_var,
                       bg="#1c1f26", fg="white", selectcolor="#0d0f12",
                       activebackground="#1c1f26").pack(anchor="w", padx=10)
        self.target_var = tk.StringVar(value="Русский")
        ttk.Combobox(left, textvariable=self.target_var, values=list(TARGET_LANGUAGES),
                     state="readonly").pack(fill="x", padx=10)
        self._label(left, "КАЧЕСТВО РАСПОЗНАВАНИЯ")
        self.model_var = tk.StringVar(value="small")
        ttk.Combobox(left, textvariable=self.model_var,
                     values=["tiny", "base", "small", "medium", "large-v3"],
                     state="readonly").pack(fill="x", padx=10)
        tk.Label(left, text="Модель скачивается при первом запуске.\nРаспознавание работает локально; перевод\nтребует интернет-соединения.",
                 bg="#1c1f26", fg="#64748b", justify="left", font=("Arial", 8)).pack(anchor="w", padx=10, pady=5)

        self._label(left, "КАК ПОКАЗЫВАТЬ СУБТИТРЫ")
        self.mode_var = tk.StringVar(value="Каждое слово сразу")
        for value, label in [
            ("Буквы по времени", "По буквам — печатает слово синхронно"),
            ("Каждое слово сразу", "Слово целиком сразу"),
            ("Фраза (от 3 слов)", "Фразами — минимум 3 слова"),
        ]:
            tk.Radiobutton(left, text=label, variable=self.mode_var, value=value,
                           bg="#1c1f26", fg="white", selectcolor="#0d0f12",
                           activebackground="#1c1f26", wraplength=260, justify="left"
                           ).pack(anchor="w", padx=10, pady=2)

        self._label(left, "РАСКЛАДКА СЛОВ")
        self.layout_var = tk.StringVar(value="Сетка")
        layout_box = ttk.Combobox(left, textvariable=self.layout_var,
                    values=["Сетка", "Каждое слово на отдельной полке", "В одну строку"],
                    state="readonly")
        layout_box.pack(fill="x", padx=10)
        layout_box.bind("<<ComboboxSelected>>", lambda e: self._apply_layout())

        self._label(left, "ОФОРМЛЕНИЕ")
        self.font_var = tk.StringVar(value=self.app.cur_font.get("name", "Arial"))
        font_names = [f["name"] for f in self.app.fonts]
        font_box = ttk.Combobox(left, textvariable=self.font_var, values=font_names,
                     state="readonly")
        font_box.pack(fill="x", padx=10)
        font_box.bind("<<ComboboxSelected>>", lambda e: self._draw_items())
        self.font_size = tk.IntVar(value=48)
        tk.Label(left, text="Размер шрифта", bg="#1c1f26", fg="#cbd5e1").pack(anchor="w", padx=10, pady=(7, 0))
        tk.Scale(left, from_=18, to=110, variable=self.font_size, orient="horizontal",
                 bg="#1c1f26", fg="white", highlightthickness=0).pack(fill="x", padx=10)
        colors = tk.Frame(left, bg="#1c1f26")
        colors.pack(fill="x", padx=10, pady=6)
        tk.Button(colors, text="Цвет букв", command=self._pick_text,
                  bg="#334155", fg="white", relief="flat").pack(side="left", expand=True, fill="x", padx=(0, 3))
        tk.Button(colors, text="Цвет плашки", command=self._pick_badge,
                  bg="#334155", fg="white", relief="flat").pack(side="left", expand=True, fill="x", padx=(3, 0))
        self.badge_alpha = tk.IntVar(value=85)
        tk.Label(left, text="Непрозрачность плашки", bg="#1c1f26", fg="#cbd5e1").pack(anchor="w", padx=10)
        tk.Scale(left, from_=0, to=100, variable=self.badge_alpha, orient="horizontal",
                 bg="#1c1f26", fg="white", highlightthickness=0).pack(fill="x", padx=10)
        self.stroke = tk.IntVar(value=1)
        tk.Label(left, text="Обводка текста", bg="#1c1f26", fg="#cbd5e1").pack(anchor="w", padx=10)
        tk.Scale(left, from_=0, to=8, variable=self.stroke, orient="horizontal",
                 bg="#1c1f26", fg="white", highlightthickness=0).pack(fill="x", padx=10)

        right = tk.Frame(body, bg="#181b22", highlightbackground="#2e3440", highlightthickness=1)
        right.pack(side="left", fill="both", expand=True)
        tk.Label(right, text="ПРЕДПРОСМОТР — перетаскивай каждое слово мышью отдельно",
                 bg="#181b22", fg="#cbd5e1", font=("Arial", 10, "bold")).pack(anchor="w", padx=12, pady=10)
        self.canvas = tk.Canvas(right, bg="#090b0f", highlightthickness=0, height=490)
        self.canvas.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        self.canvas.drop_target_register(DND_FILES)
        self.canvas.dnd_bind("<<Drop>>", self._drop_file)
        self.file_label.drop_target_register(DND_FILES)
        self.file_label.dnd_bind("<<Drop>>", self._drop_file)
        self.canvas.bind("<Configure>", lambda e: self._draw_items())
        self.canvas.bind("<Button-1>", self._drag_start)
        self.canvas.bind("<B1-Motion>", self._drag_move)
        self.canvas.bind("<ButtonRelease-1>", self._drag_end)
        self.canvas.bind("<Double-Button-1>", self._edit_item)
        self.hint = tk.Label(right, text="После распознавания каждое слово станет отдельным объектом. Двойной щелчок — изменить текст.",
                             bg="#181b22", fg="#64748b", font=("Arial", 8))
        self.hint.pack(anchor="w", padx=12, pady=(0, 5))
        list_frame = tk.Frame(right, bg="#181b22")
        list_frame.pack(fill="x", padx=12, pady=(0, 8))
        self.word_list = ttk.Treeview(list_frame, columns=("time", "text"), show="headings", height=5)
        self.word_list.heading("time", text="ВРЕМЯ")
        self.word_list.heading("text", text="СЛОВО / ФРАЗА")
        self.word_list.column("time", width=75, minwidth=65, stretch=False)
        self.word_list.column("text", width=600, minwidth=180)
        word_scroll = ttk.Scrollbar(list_frame, orient="vertical", command=self.word_list.yview)
        self.word_list.configure(yscrollcommand=word_scroll.set)
        self.word_list.pack(side="left", fill="x", expand=True)
        word_scroll.pack(side="right", fill="y")
        self.word_list.bind("<<TreeviewSelect>>", self._select_word)

        bottom = tk.Frame(self, bg="#1c1f26")
        bottom.pack(fill="x", padx=12, pady=(0, 10))
        self.process_btn = tk.Button(bottom, text="РАСПОЗНАТЬ И СОЗДАТЬ СУБТИТРЫ",
                                     command=self._process, bg="#2563eb", fg="white",
                                     relief="flat", font=("Arial", 9, "bold"), padx=12, pady=8)
        self.process_btn.pack(side="left", padx=8, pady=8)
        tk.Button(bottom, text="СОХРАНИТЬ MOV (ПРОЗРАЧНЫЙ ФОН)",
                  command=lambda: self._export(False), bg="#0f766e", fg="white",
                  relief="flat", padx=10, pady=8).pack(side="left", padx=5)
        tk.Button(bottom, text="СОХРАНИТЬ MP4 (СУБТИТРЫ В КАДРЕ)",
                  command=lambda: self._export(True), bg="#15803d", fg="white",
                  relief="flat", padx=10, pady=8).pack(side="left", padx=5)
        self.progress = ttk.Progressbar(bottom, mode="determinate", length=150)
        self.progress.pack(side="right", padx=10)
        self.status = tk.Label(bottom, text="Ожидаю файл", bg="#1c1f26", fg="#94a3b8",
                               font=("Arial", 8))
        self.status.pack(side="right", padx=8)

    def _choose(self):
        path = filedialog.askopenfilename(parent=self, filetypes=[("Аудио и видео", "*.*")])
        if path:
            self._set_file(path)

    def _drop_file(self, event):
        try:
            paths = self.tk.splitlist(event.data)
            if paths:
                self._set_file(paths[0])
        except Exception as exc:
            self.status.configure(text=f"Ошибка файла: {exc}")

    def _set_file(self, path):
        if not os.path.isfile(path):
            return
        self.path, self.data, self.items = path, None, []
        self.preview_source = None
        try:
            self.preview_dimensions, has_video = probe_media(path)
            if has_video:
                self.preview_source = load_video_preview(path)
        except Exception:
            self.preview_dimensions = (16, 9)
        self.file_label.configure(text=os.path.basename(path), fg="#e2e8f0")
        self.status.configure(text="Файл загружен — нажми «Распознать»")
        self._draw_items()

    def _pick_text(self):
        c = colorchooser.askcolor(parent=self)[0]
        if c:
            self.text_color = tuple(map(int, c))
            self._draw_items()

    def _pick_badge(self):
        c = colorchooser.askcolor(parent=self)[0]
        if c:
            self.badge_color = tuple(map(int, c))
            self._draw_items()

    def _font_path(self):
        name = self.font_var.get()
        for font in self.app.fonts:
            if font["name"] == name:
                return font["path"]
        return self.app.cur_font["path"]

    def _process(self):
        if not self.path:
            messagebox.showwarning("Нет файла", "Сначала перетащи аудио или видеофайл.", parent=self)
            return
        self.process_btn.configure(state="disabled")
        source = SOURCE_LANGUAGES.get(self.source_var.get(), "auto")
        target = TARGET_LANGUAGES.get(self.target_var.get(), "ru")
        input_path = self.path
        model_size = self.model_var.get()
        translate = self.translate_var.get()
        mode = self.mode_var.get()
        def work():
            try:
                data = transcribe_media(input_path, model_size, source, target,
                                        translate,
                                        lambda p, m: self.after(0, self._progress, p, m))
                items = make_items(data, mode)
                self.after(0, self._process_done, data, items)
            except Exception as exc:
                self.after(0, self._process_error, str(exc))
        threading.Thread(target=work, daemon=True).start()

    def _progress(self, value, message):
        self.progress["value"] = value
        self.status.configure(text=message)

    def _process_done(self, data, items):
        self.data, self.items = data, items
        self.selected = 0 if items else None
        self._populate_word_list()
        self.process_btn.configure(state="normal")
        self._apply_layout()
        self.status.configure(text=f"Готово: {len(items)} объектов · язык речи: {data['detected_language']}")

    def _process_error(self, message):
        self.process_btn.configure(state="normal")
        self.status.configure(text="Ошибка обработки")
        messagebox.showerror("Автосубтитры", message, parent=self)

    def _populate_word_list(self):
        for row in self.word_list.get_children():
            self.word_list.delete(row)
        for index, item in enumerate(self.items):
            self.word_list.insert("", "end", iid=str(index),
                                  values=(f"{float(item['start']):.2f}", item["text"]))
        if self.items:
            self.word_list.selection_set("0")
            self.word_list.see("0")

    def _select_word(self, event=None):
        selection = self.word_list.selection()
        if selection:
            self.selected = int(selection[0])
            self._draw_items()

    def _apply_layout(self):
        if not self.items:
            self._draw_items()
            return
        layout = self.layout_var.get()
        for index, item in enumerate(self.items):
            if layout == "Каждое слово на отдельной полке":
                item["x"] = 0.5
                item["y"] = max(0.06, 0.84 - index * 0.065)
            elif layout == "В одну строку":
                item["x"] = 0.08 + (index % 7) * 0.14
                item["y"] = max(0.06, 0.84 - (index // 7) * 0.065)
            else:
                item["x"] = 0.10 + (index % 7) * 0.13
                item["y"] = max(0.06, 0.83 - (index // 7) * 0.065)
        self._draw_items()

    def _hex(self, rgb):
        return "#%02x%02x%02x" % tuple(rgb)

    def _preview_geometry(self):
        cw, ch = max(1, self.canvas.winfo_width()), max(1, self.canvas.winfo_height())
        vw, vh = self.data["dimensions"] if self.data else self.preview_dimensions
        scale = min(cw / max(1, vw), ch / max(1, vh))
        pw, ph = vw * scale, vh * scale
        return (cw - pw) / 2, (ch - ph) / 2, pw, ph

    def _draw_items(self):
        if not hasattr(self, "canvas"):
            return
        self.canvas.delete("all")
        x0, y0, pw, ph = self._preview_geometry()
        self.canvas.create_rectangle(x0, y0, x0 + pw, y0 + ph,
                                     fill="#090b0f", outline="#334155", width=1)
        if self.preview_source is not None:
            frame = self.preview_source.resize((max(1, int(pw)), max(1, int(ph))),
                                                Image.Resampling.LANCZOS)
            self.preview_tk = ImageTk.PhotoImage(frame)
            self.canvas.create_image(x0, y0, image=self.preview_tk, anchor="nw")
        self.canvas.create_line(x0, y0 + ph * .66, x0 + pw, y0 + ph * .66,
                                fill="#64748b", dash=(4, 4))
        self.canvas.create_text(14, 14, text="ПЕРЕТАСКИВАЙ КАЖДОЕ СЛОВО ОТДЕЛЬНО",
                               fill="#64748b", anchor="nw", font=("Arial", 9))
        font_family = self.font_var.get().split(" (")[0] if self.font_var.get() else "Arial"
        preview_font = tkfont.Font(family=font_family, size=11, weight="bold")
        preview_text_color = self._hex(self.text_color)
        preview_badge_color = self._hex(self.badge_color)
        visible_indices = range(len(self.items))
        if len(self.items) > 25:
            visible_indices = [self.selected if self.selected is not None else 0]
        for index in visible_indices:
            item = self.items[index]
            x, y = x0 + item.get("x", .5) * pw, y0 + item.get("y", .8) * ph
            tag = f"subtitle_{index}"
            text_id = self.canvas.create_text(x, y, text=item["text"],
                    fill=preview_text_color, font=preview_font, tags=(tag, "subtitle"), anchor="center")
            bounds = self.canvas.bbox(text_id) or (x-20, y-12, x+20, y+12)
            pad = 7
            fill = "#2563eb" if index == self.selected else preview_badge_color
            rect_id = self.canvas.create_rectangle(bounds[0]-pad, bounds[1]-5,
                    bounds[2]+pad, bounds[3]+5, fill=fill, outline="", tags=(tag, "subtitle"))
            self.canvas.tag_lower(rect_id, text_id)
        if not self.items:
            self.canvas.create_text(w/2, h/2, text="Здесь появятся распознанные слова",
                                    fill="#64748b", font=("Arial", 14))

    def _find_item(self, x, y):
        for canvas_id in reversed(self.canvas.find_overlapping(x, y, x, y)):
            for tag in self.canvas.gettags(canvas_id):
                if tag.startswith("subtitle_"):
                    try:
                        return int(tag.split("_", 1)[1])
                    except ValueError:
                        pass
        return None

    def _drag_start(self, event):
        self.selected = self._find_item(event.x, event.y)
        if self.selected is not None:
            self.drag_data = (event.x, event.y)
            self.word_list.selection_set(str(self.selected))
            self.word_list.see(str(self.selected))
            self._draw_items()

    def _drag_move(self, event):
        if self.selected is None or self.drag_data is None:
            return
        x0, y0, pw, ph = self._preview_geometry()
        self.items[self.selected]["x"] = max(.02, min(.98, (event.x - x0) / max(1, pw)))
        self.items[self.selected]["y"] = max(.04, min(.96, (event.y - y0) / max(1, ph)))
        self._draw_items()

    def _drag_end(self, event):
        self.drag_data = None

    def _edit_item(self, event):
        index = self._find_item(event.x, event.y)
        if index is None:
            return
        from tkinter import simpledialog
        value = simpledialog.askstring("Изменить субтитр", "Текст:", initialvalue=self.items[index]["text"], parent=self)
        if value is not None:
            self.items[index]["text"] = value
            self._draw_items()

    def _style(self):
        return {"font_path": self._font_path(), "font_size": self.font_size.get(),
                "text_color": self.text_color, "badge_color": self.badge_color,
                "badge_alpha": self.badge_alpha.get(), "stroke": self.stroke.get()}

    def _export(self, mp4):
        if not self.path or not self.data or not self.items:
            messagebox.showwarning("Нет субтитров", "Сначала загрузи файл и создай субтитры.", parent=self)
            return
        if mp4 and not self.data["has_video"]:
            messagebox.showwarning("Нужен видеофайл", "Для MP4 с вшитыми субтитрами загрузи видео. Для аудио используй MOV с прозрачностью.", parent=self)
            return
        ext = ".mp4" if mp4 else ".mov"
        path = filedialog.asksaveasfilename(parent=self, defaultextension=ext,
                 filetypes=[("MP4 с субтитрами", "*.mp4")] if mp4 else [("MOV ProRes 4444 с альфа-каналом", "*.mov")])
        if not path:
            return
        self.process_btn.configure(state="disabled")
        input_path = self.path
        items_snapshot = [dict(item) for item in self.items]
        duration = self.data["duration"]
        style = self._style()
        def work():
            try:
                export_subtitles(input_path, path, items_snapshot, duration, style,
                                 lambda p, m: self.after(0, self._progress, p, m))
                self.after(0, lambda: self._export_done(path))
            except Exception as exc:
                self.after(0, lambda: self._process_error(str(exc)))
        threading.Thread(target=work, daemon=True).start()

    def _export_done(self, path):
        self.process_btn.configure(state="normal")
        self.status.configure(text="Сохранено: " + os.path.basename(path))
        messagebox.showinfo("Готово", "Файл сохранён:\n" + path, parent=self)
