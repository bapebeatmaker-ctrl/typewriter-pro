import tkinter as tk
import math
from tkinter import ttk
from tkinterdnd2 import DND_FILES
from kbd_sound import SOUND_PROFILES
from type_render import BADGE_STYLES

class RotaryDial(tk.Canvas):
    """Compact skateboard-wheel dial with vertical drag and mouse-wheel control."""
    def __init__(self, parent, label, initial=50, command=None):
        super().__init__(parent, width=126, height=76, bg="#1c1f26",
                         highlightthickness=0, cursor="sb_v_double_arrow")
        self.label = label
        self.value = max(0, min(100, int(initial)))
        self.command = command
        self._drag_y = None
        self._drag_value = self.value
        self._angle = -135.0 + self.value * 2.7
        self._draw()
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<MouseWheel>", self._wheel)
        self.bind("<Button-4>", lambda e: self.set(self.value + 2))
        self.bind("<Button-5>", lambda e: self.set(self.value - 2))

    def get(self):
        return self.value

    def set(self, value):
        new_value = max(0, min(100, int(round(float(value)))))
        if new_value == self.value:
            return
        self.value = new_value
        self._angle = -135.0 + self.value * 2.7
        self._draw()
        if self.command:
            self.command(str(self.value))

    def _draw(self):
        self.delete("all")
        self.create_text(8, 11, text=self.label, fill="#cbd5e1",
                         font=("Arial", 8, "bold"), anchor="w")
        cx, cy, r = 43, 46, 25
        self.create_oval(cx-r, cy-r, cx+r, cy+r,
                         fill="#080a0d", outline="#64748b", width=2)
        self.create_oval(cx-r+4, cy-r+4, cx+r-4, cy+r-4,
                         fill="#303944", outline="#94a3b8", width=1)
        self.create_oval(cx-14, cy-14, cx+14, cy+14,
                         fill="#111827", outline="#38bdf8", width=2)
        a = math.radians(self._angle)
        px, py = cx + math.cos(a)*10, cy + math.sin(a)*10
        self.create_line(cx, cy, px, py, fill="#f8fafc", width=3, capstyle="round")
        self.create_oval(cx-3, cy-3, cx+3, cy+3, fill="#38bdf8", outline="")
        for deg in range(0, 360, 45):
            a = math.radians(deg)
            x1, y1 = cx + math.cos(a)*20, cy + math.sin(a)*20
            x2, y2 = cx + math.cos(a)*23, cy + math.sin(a)*23
            self.create_line(x1, y1, x2, y2, fill="#cbd5e1", width=2)
        self.create_text(88, 42, text=str(self.value) + "%", fill="#ffffff",
                         font=("Arial", 13, "bold"), anchor="center")
        self.create_text(88, 58, text="↑ / ↓", fill="#38bdf8",
                         font=("Arial", 7, "bold"), anchor="center")

    def _press(self, event):
        self._drag_y = event.y_root
        self._drag_value = self.value

    def _drag(self, event):
        if self._drag_y is None:
            return
        self.set(self._drag_value + (self._drag_y - event.y_root) * 1.5)

    def _release(self, event):
        self._drag_y = None

    def _wheel(self, event):
        self.set(self.value + (2 if event.delta > 0 else -2))
        return "break"


class RightControlPanel(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg="#1c1f26")
        self.app = app

    def _on_panel_wheel(self, event):
        self.panel_canvas.yview_scroll(int(-event.delta / 120), "units")
        return "break"
        # Scrollable panel keeps every control reachable on the fixed-size window.
        shell = tk.Frame(self, bg="#1c1f26")
        shell.pack(fill="both", expand=True)
        self.panel_canvas = tk.Canvas(shell, bg="#1c1f26", highlightthickness=0)
        panel_scroll = ttk.Scrollbar(shell, orient="vertical", command=self.panel_canvas.yview)
        self.panel_canvas.configure(yscrollcommand=panel_scroll.set)
        panel_scroll.pack(side="right", fill="y")
        self.panel_canvas.pack(side="left", fill="both", expand=True)
        content = tk.Frame(self.panel_canvas, bg="#1c1f26")
        self.panel_window = self.panel_canvas.create_window((0, 0), window=content, anchor="nw")
        content.bind("<Configure>", lambda e: self.panel_canvas.configure(
            scrollregion=self.panel_canvas.bbox("all")))
        self.panel_canvas.bind("<Configure>", lambda e: self.panel_canvas.itemconfigure(
            self.panel_window, width=e.width))
        self.panel_canvas.bind("<MouseWheel>", self._on_panel_wheel)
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

        lbl("ТОЧНЫЕ НАСТРОЙКИ — 0–100%")
        dial_grid = tk.Frame(content, bg="#1c1f26")
        dial_grid.pack(fill="x", padx=5, pady=(0, 2))
        self.b_alpha = RotaryDial(dial_grid, "ПЛАШКА", 90, lambda v: app._update_preview())
        self.f_size = RotaryDial(dial_grid, "РАЗМЕР", 36, lambda v: app._update_preview())
        self.stroke_w = RotaryDial(dial_grid, "ОБВОДКА", 0, lambda v: app._update_preview())
        self.speed_sl = RotaryDial(dial_grid, "СКОРОСТЬ", 55, lambda v: app._update_preview())
        for dial, row, column in ((self.b_alpha,0,0),(self.f_size,0,1),
                                  (self.stroke_w,1,0),(self.speed_sl,1,1)):
            dial.grid(row=row, column=column, padx=1, pady=0, sticky="nsew")
        dial_grid.grid_columnconfigure(0, weight=1)
        dial_grid.grid_columnconfigure(1, weight=1)

        lbl("ЗВУК КЛАВИАТУРЫ")
        self.snd_var = tk.StringVar(value=SOUND_PROFILES[0])
        cb_s = ttk.Combobox(content, textvariable=self.snd_var, values=SOUND_PROFILES, state="readonly")
        cb_s.pack(fill="x", padx=10)
        cb_s.bind("<<ComboboxSelected>>", app._on_snd_change)

        # Keyboard clicks are ON by default in auto-subtitles; this checkbox mutes them.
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
        from subtitles_engine import WHISPER_LANGUAGES, LANGUAGES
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


        self.hum_var = tk.BooleanVar(value=True)
        tk.Checkbutton(content, text="Живой ритм человека (Humanize)", variable=self.hum_var, bg="#1c1f26", fg="white", selectcolor="#0d0f12", activebackground="#1c1f26").pack(anchor="w", padx=10, pady=(3, 0))
