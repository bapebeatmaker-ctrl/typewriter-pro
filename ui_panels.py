import tkinter as tk
import math
from tkinter import ttk
from tkinterdnd2 import DND_FILES
from kbd_sound import SOUND_PROFILES
from type_render import BADGE_STYLES

class PercentControl(tk.Frame):
    """Compact blue-outlined numeric control with smooth wheel/drag/keyboard input."""
    def __init__(self, parent, label, initial=50, command=None):
        super().__init__(parent, bg="#1c1f26", width=132, height=62)
        self.pack_propagate(False)
        self.label = label
        self.value = max(0, min(100, int(initial)))
        self.command = command
        self._drag_y = None
        self._drag_value = self.value
        self._controls = []
        shell = tk.Frame(self, bg="#1c1f26", highlightbackground="#38bdf8",
                         highlightcolor="#38bdf8", highlightthickness=1)
        shell.place(x=2, y=1, width=128, height=35)
        self.entry = tk.Entry(shell, justify="center", bd=0, relief="flat",
                              bg="#1c1f26", fg="#38bdf8", insertbackground="#38bdf8",
                              selectbackground="#2563eb", selectforeground="white",
                              font=("Arial", 12, "bold"), width=5)
        self.entry.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=1)
        arrows = tk.Frame(shell, bg="#1c1f26", width=22)
        arrows.pack(side="right", fill="y", padx=(0, 2))
        tk.Label(arrows, text="▲", bg="#1c1f26", fg="#38bdf8",
                 font=("Arial", 8, "bold")).pack(fill="x", expand=True)
        tk.Label(arrows, text="▼", bg="#1c1f26", fg="#38bdf8",
                 font=("Arial", 8, "bold")).pack(fill="x", expand=True)
        tk.Label(self, text=label, bg="#1c1f26", fg="#cbd5e1",
                 font=("Arial", 8, "bold")).place(x=3, y=39)
        self._write_value()
        self.entry.bind("<MouseWheel>", self._wheel)
        self.entry.bind("<Button-4>", lambda e: self._step(1))
        self.entry.bind("<Button-5>", lambda e: self._step(-1))
        self.entry.bind("<ButtonPress-1>", self._press, add="+")
        self.entry.bind("<B1-Motion>", self._drag)
        self.entry.bind("<ButtonRelease-1>", self._release)
        self.entry.bind("<KeyPress-Up>", lambda e: self._step(1))
        self.entry.bind("<KeyPress-Down>", lambda e: self._step(-1))
        self.entry.bind("<KeyPress-Left>", self._previous)
        self.entry.bind("<KeyPress-Right>", self._next)
        self.entry.bind("<Return>", self._commit)
        self.entry.bind("<KP_Enter>", self._commit)
        self.entry.bind("<FocusOut>", self._commit)
        self.entry.bind("<KeyRelease>", self._typed)
        self.entry.bind("<FocusIn>", lambda e: self.entry.select_range(0, "end"))
        for widget in (self, shell, arrows, *arrows.winfo_children()):
            widget.bind("<MouseWheel>", self._wheel)
            widget.bind("<ButtonPress-1>", self._press, add="+")
            widget.bind("<B1-Motion>", self._drag)
            widget.bind("<ButtonRelease-1>", self._release)

    def get(self):
        return self.value

    def set(self, value):
        try:
            new_value = max(0, min(100, int(round(float(value)))))
        except (TypeError, ValueError):
            return
        if new_value == self.value:
            return
        self.value = new_value
        self._write_value()
        if self.command:
            self.command(str(self.value))

    def _write_value(self):
        self.entry.delete(0, "end")
        self.entry.insert(0, str(self.value))

    def _step(self, amount):
        self.set(self.value + amount)
        return "break"

    def _wheel(self, event):
        delta = 1 if event.delta > 0 else -1
        if abs(event.delta) >= 120:
            delta *= max(1, abs(event.delta) // 120)
        self._step(delta)
        return "break"

    def _press(self, event):
        self._drag_y = event.y_root
        self._drag_value = self.value

    def _drag(self, event):
        if self._drag_y is None:
            return "break"
        change = int(round((self._drag_y - event.y_root) / 3.0))
        self.set(self._drag_value + change)
        return "break"

    def _release(self, event):
        self._drag_y = None

    def _typed(self, event=None):
        if event and event.keysym in ("Return", "KP_Enter", "Up", "Down", "Left", "Right"):
            return
        raw = self.entry.get().strip()
        if raw.isdigit():
            new_value = max(0, min(100, int(raw)))
            if new_value != self.value:
                self.value = new_value
                if self.command:
                    self.command(str(self.value))

    def _commit(self, event=None):
        raw = self.entry.get().strip()
        if raw.isdigit():
            new_value = max(0, min(100, int(raw)))
            changed = new_value != self.value
            self.value = new_value
            self._write_value()
            if changed and self.command:
                self.command(str(self.value))
        else:
            self._write_value()
        return "break"

    def _previous(self, event=None):
        self._commit()
        controls = self.controls
        index = controls.index(self)
        controls[(index - 1) % len(controls)].entry.focus_set()
        return "break"

    def _next(self, event=None):
        self._commit()
        controls = self.controls
        index = controls.index(self)
        controls[(index + 1) % len(controls)].entry.focus_set()
        return "break"

class RightControlPanel(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg="#1c1f26")
        self.app = app

        content = tk.Frame(self, bg="#1c1f26")
        content.pack(fill="both", expand=True)
        self.panel_canvas = None
        self.ratios = {"9:16 (Shorts 1080x1920)": (1080, 1920), "16:9 (FullHD 1920x1080)": (1920, 1080), "1:1 (Квадрат 1080x1080)": (1080, 1080)}

        def lbl(t):
            tk.Label(content, text=t, bg="#1c1f26", fg="#94a3b8", font=("Arial", 8, "bold")).pack(anchor="w", padx=10, pady=(4, 1))

        lbl("ФОРМАТ КАДРА")
        self.ratio_var = tk.StringVar(value="9:16 (Shorts 1080x1920)")
        cb_r = ttk.Combobox(content, textvariable=self.ratio_var, values=list(self.ratios.keys()), state="readonly")
        cb_r.pack(fill="x", padx=10)
        cb_r.bind("<<ComboboxSelected>>", lambda e: app._update_preview())

        lbl("ПЛАШКА ПОД ТЕКСТОМ")
        self.badge_var = tk.StringVar(value=BADGE_STYLES[2])
        cb_b = ttk.Combobox(content, textvariable=self.badge_var, values=BADGE_STYLES, state="readonly")
        cb_b.pack(fill="x", padx=10)
        cb_b.bind("<<ComboboxSelected>>", lambda e: app._update_preview())

        lbl("ЦВЕТ ТЕКСТА / ПЛАШКИ")
        cf = tk.Frame(content, bg="#1c1f26")
        cf.pack(fill="x", padx=10)
        text_color_box = tk.Frame(cf, bg="#1c1f26")
        text_color_box.pack(side="left", fill="x", expand=True, padx=(0, 3))
        tk.Button(text_color_box, text="Цвет текста", bg="#2d333f", fg="white", relief="flat", command=app._pick_tcol).pack(side="left", fill="x", expand=True)
        self.text_color_swatch = tk.Frame(text_color_box, bg="#ffffff", width=25, height=25, highlightbackground="#94a3b8", highlightthickness=1)
        self.text_color_swatch.pack(side="right", padx=4)
        self.text_color_swatch.pack_propagate(False)
        badge_color_box = tk.Frame(cf, bg="#1c1f26")
        badge_color_box.pack(side="left", fill="x", expand=True, padx=(3, 0))
        tk.Button(badge_color_box, text="Цвет плашки", bg="#2d333f", fg="white", relief="flat", command=app._pick_bcol).pack(side="left", fill="x", expand=True)
        self.badge_color_swatch = tk.Frame(badge_color_box, bg="#dc2626", width=25, height=25, highlightbackground="#94a3b8", highlightthickness=1)
        self.badge_color_swatch.pack(side="right", padx=4)
        self.badge_color_swatch.pack_propagate(False)

        lbl("ИНТЕНСИВНОСТЬ — 0–100%")
        dial_grid = tk.Frame(content, bg="#1c1f26")
        dial_grid.pack(fill="x", padx=5, pady=(1, 4))
        self.b_alpha = PercentControl(dial_grid, "ПЛАШКА", 90, lambda v: app._update_preview())
        self.f_size = PercentControl(dial_grid, "ШРИФТ", 36, lambda v: app._update_preview())
        self.stroke_w = PercentControl(dial_grid, "ОБВОДКА", 0, lambda v: app._update_preview())
        self.speed_sl = PercentControl(dial_grid, "СКОРОСТЬ", 55, lambda v: app._update_preview())
        self._percent_controls = [self.b_alpha, self.f_size, self.stroke_w, self.speed_sl]
        for control in self._percent_controls:
            control.controls = self._percent_controls
        for dial, row, column in ((self.b_alpha,0,0),(self.f_size,0,1),
                                  (self.stroke_w,1,0),(self.speed_sl,1,1)):
            dial.grid(row=row, column=column, padx=1, pady=1, sticky="nsew")
        dial_grid.grid_columnconfigure(0, weight=1)
        dial_grid.grid_columnconfigure(1, weight=1)

        lbl("ЗВУК КЛАВИАТУРЫ")
        self.snd_var = tk.StringVar(value=SOUND_PROFILES[0])
        cb_s = ttk.Combobox(content, textvariable=self.snd_var, values=SOUND_PROFILES, state="readonly")
        cb_s.pack(fill="x", padx=10)
        self.sound_box = cb_s
        cb_s.bind("<<ComboboxSelected>>", app._on_snd_change)
        cb_s.bind("<KeyPress-Up>", app._begin_sound_navigation)
        cb_s.bind("<KeyPress-Down>", app._begin_sound_navigation)
        cb_s.bind("<ButtonPress-1>", app._begin_sound_mouse)
        cb_s.bind("<KeyRelease>", app._on_sound_key_release)
        cb_s.bind("<Return>", app._commit_snd_selection)
        cb_s.bind("<KP_Enter>", app._commit_snd_selection)
        # Стрелки внутри раскрытого списка: помечаем навигацию, звук играет через опрос значения.
        try:
            popdown = cb_s.tk.call("ttk::combobox::PopdownWindow", cb_s)
            sound_list = cb_s.nametowidget(str(popdown) + ".f.l")
            sound_list.bind("<KeyPress-Up>", app._begin_sound_navigation, add="+")
            sound_list.bind("<KeyPress-Down>", app._begin_sound_navigation, add="+")
            sound_list.bind("<KeyRelease-Up>", app._on_sound_browse, add="+")
            sound_list.bind("<KeyRelease-Down>", app._on_sound_browse, add="+")
            sound_list.bind("<KeyPress-Return>", app._begin_sound_mouse, add="+")
            sound_list.bind("<KeyPress-KP_Enter>", app._begin_sound_mouse, add="+")
        except Exception:
            pass

        self.subtitle_mute_var = tk.BooleanVar(value=False)
        self.subtitle_mute_check = tk.Checkbutton(
            content, text="ОТКЛЮЧИТЬ ЗВУК КЛАВИАТУРЫ",
            variable=self.subtitle_mute_var, bg="#253447", fg="#ffffff",
            activeforeground="#ffffff", selectcolor="#0d0f12",
            activebackground="#253447", font=("Arial", 9, "bold"),
            wraplength=250, justify="left", anchor="w",
            highlightthickness=1, highlightbackground="#38bdf8")
        self.subtitle_mute_check.pack(fill="x", anchor="w", padx=10, pady=(5, 6))

        lbl("МОЙ ЗВУК")
        self.custom_sound_drop = tk.Frame(content, bg="#252a33", highlightbackground="#475569", highlightthickness=1, height=62)
        self.custom_sound_drop.pack(fill="x", padx=10, pady=(1, 0))
        self.custom_sound_drop.pack_propagate(False)
        tk.Button(
            self.custom_sound_drop, text="ВЫБРАТЬ АУДИОФАЙЛ",
            bg="#334155", fg="white", activebackground="#475569",
            relief="flat", cursor="hand2", command=app._choose_custom_sound
        ).pack(fill="x", padx=7, pady=(4, 2), ipady=1)
        self.custom_sound_label = tk.Label(
            self.custom_sound_drop, text="или перетащи файл сюда",
            bg="#252a33", fg="#94a3b8", font=("Arial", 8), wraplength=245
        )
        self.custom_sound_label.pack(fill="x", padx=5, pady=(0, 2))
        self.custom_sound_drop.drop_target_register(DND_FILES)
        self.custom_sound_drop.dnd_bind("<<Drop>>", app._on_custom_sound_drop)

        lbl("ВИДЕО / АУДИО ДЛЯ АВТОСУБТИТРОВ")
        self.subtitle_drop = tk.Frame(content, bg="#252a33", highlightbackground="#475569", highlightthickness=1, height=56)
        self.subtitle_drop.pack(fill="x", padx=10, pady=(1, 2))
        self.subtitle_drop.pack_propagate(False)
        self.subtitle_button = tk.Button(self.subtitle_drop, text="ВЫБРАТЬ ВИДЕО / АУДИО",
                  bg="#3b82f6", activebackground="#2563eb", fg="white",
                  activeforeground="white", relief="flat", cursor="hand2",
                  command=app._choose_subtitle_media)
        self.subtitle_button.pack(fill="x", padx=7, pady=(3, 1), ipady=1)
        self.subtitle_file_label = tk.Label(self.subtitle_drop, text="или перетащи файл сюда",
                  bg="#252a33", fg="#94a3b8", font=("Arial", 8), wraplength=245)
        self.subtitle_file_label.pack(fill="x", padx=5, pady=(0, 2))
        self.subtitle_drop.drop_target_register(DND_FILES)
        self.subtitle_drop.dnd_bind("<<Drop>>", app._on_subtitle_media_drop)

        def set_subtitle_active(active):
            if active:
                self.subtitle_drop.configure(bg="#122d46", highlightbackground="#38bdf8",
                                             highlightcolor="#38bdf8", highlightthickness=2)
                self.subtitle_file_label.configure(bg="#122d46", fg="#bfdbfe")
                self.subtitle_button.configure(bg="#3b82f6", activebackground="#2563eb")
            else:
                self.subtitle_drop.configure(bg="#252a33", highlightbackground="#475569",
                                             highlightcolor="#475569", highlightthickness=1)
                self.subtitle_file_label.configure(bg="#252a33", fg="#94a3b8")
                self.subtitle_button.configure(bg="#3b82f6", activebackground="#2563eb")

        self.set_subtitle_active = set_subtitle_active

        tk.Button(content, text="ВЕРНУТЬСЯ К ОБЫЧНОЙ ПЕЧАТИ",
                  bg="#475569", fg="white", relief="flat",
                  command=app._clear_subtitle_media).pack(fill="x", padx=10, pady=(0, 2))

        lbl("ЯЗЫКИ СУБТИТРОВ")
        from subtitles_engine import WHISPER_LANGUAGES, LANGUAGES, SUBTITLE_LAYOUTS
        self.subtitle_source_var = tk.StringVar(value="Автоопределение")
        self.subtitle_source_box = ttk.Combobox(content, textvariable=self.subtitle_source_var,
                    values=list(WHISPER_LANGUAGES.keys()), state="readonly")
        self.subtitle_source_box.pack(fill="x", padx=10, pady=(0, 1))
        self.subtitle_target_var = tk.StringVar(value="Русский")
        self.subtitle_target_box = ttk.Combobox(content, textvariable=self.subtitle_target_var,
                    values=[name for name in LANGUAGES if name != "Автоопределение"],
                    state="readonly")
        self.subtitle_target_box.pack(fill="x", padx=10, pady=(0, 1))
        self.subtitle_translate_var = tk.BooleanVar(value=True)
        tk.Checkbutton(content, text="Переводить на выбранный язык",
                  variable=self.subtitle_translate_var, bg="#1c1f26", fg="white",
                  selectcolor="#0d0f12", activebackground="#1c1f26").pack(anchor="w", padx=10)
        lbl("РЕЖИМ ПОЯВЛЕНИЯ")
        self.subtitle_mode_var = tk.StringVar(value="Каждое слово сразу")
        self.subtitle_mode_box = ttk.Combobox(content, textvariable=self.subtitle_mode_var,
                    values=["Буквы по времени", "Каждое слово сразу", "Фраза (от 3 слов)"],
                    state="readonly")
        self.subtitle_mode_box.pack(fill="x", padx=10, pady=(0, 1))
        self.subtitle_mode_box.bind("<<ComboboxSelected>>", app._on_subtitle_mode_change)

        lbl("РАСПОЛОЖЕНИЕ НА ЭКРАНЕ")
        self.subtitle_layout_var = tk.StringVar(value=SUBTITLE_LAYOUTS[0])
        self.subtitle_layout_box = ttk.Combobox(content, textvariable=self.subtitle_layout_var,
                    values=SUBTITLE_LAYOUTS, state="readonly")
        self.subtitle_layout_box.pack(fill="x", padx=10, pady=(0, 1))
        self.subtitle_layout_box.bind("<<ComboboxSelected>>", app._on_subtitle_layout_change)

        self.hum_var = tk.BooleanVar(value=True)
        tk.Checkbutton(content, text="Живой ритм человека (Humanize)", variable=self.hum_var, bg="#1c1f26", fg="white", selectcolor="#0d0f12", activebackground="#1c1f26").pack(anchor="w", padx=10, pady=(3, 0))
