import tkinter as tk
from tkinter import ttk
from tkinterdnd2 import DND_FILES
from kbd_sound import SOUND_PROFILES
from type_render import BADGE_STYLES

class RightControlPanel(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg="#1c1f26")
        self.app = app
        scroll = tk.Canvas(self, bg="#1c1f26", highlightthickness=0)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=scroll.yview)
        scroll.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        scroll.pack(side="left", fill="both", expand=True)
        content = tk.Frame(scroll, bg="#1c1f26")
        window_id = scroll.create_window((0, 0), window=content, anchor="nw")
        content.bind("<Configure>", lambda e: scroll.configure(scrollregion=scroll.bbox("all")))
        scroll.bind("<Configure>", lambda e: scroll.itemconfigure(window_id, width=e.width))
        self.ratios = {"9:16 (Shorts 1080x1920)": (1080, 1920), "16:9 (FullHD 1920x1080)": (1920, 1080), "1:1 (Квадрат 1080x1080)": (1080, 1080)}

        def lbl(t):
            tk.Label(content, text=t, bg="#1c1f26", fg="#94a3b8", font=("Arial", 9, "bold")).pack(anchor="w", padx=12, pady=(8, 2))

        lbl("ФОРМАТ КАДРА")
        self.ratio_var = tk.StringVar(value="9:16 (Shorts 1080x1920)")
        cb_r = ttk.Combobox(content, textvariable=self.ratio_var, values=list(self.ratios.keys()), state="readonly")
        cb_r.pack(fill="x", padx=12)
        cb_r.bind("<<ComboboxSelected>>", lambda e: app._update_preview())

        lbl("ПЛАШКА ПОД ТЕКСТОМ")
        self.badge_var = tk.StringVar(value=BADGE_STYLES[2])
        cb_b = ttk.Combobox(content, textvariable=self.badge_var, values=BADGE_STYLES, state="readonly")
        cb_b.pack(fill="x", padx=12)
        cb_b.bind("<<ComboboxSelected>>", lambda e: app._update_preview())

        lbl("ЦВЕТ ТЕКСТА / ПЛАШКИ")
        cf = tk.Frame(content, bg="#1c1f26")
        cf.pack(fill="x", padx=12)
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

        lbl("ПРОЗРАЧНОСТЬ ПЛАШКИ (%)")
        self.b_alpha = tk.Scale(content, from_=10, to=100, orient="horizontal", bg="#1c1f26", fg="white", highlightthickness=0, command=lambda v: app._update_preview())
        self.b_alpha.set(90)
        self.b_alpha.pack(fill="x", padx=12)

        lbl("РАЗМЕР ШРИФТА / ОБВОДКА")
        self.f_size = tk.Scale(content, from_=28, to=130, orient="horizontal", bg="#1c1f26", fg="white", highlightthickness=0, command=lambda v: app._update_preview())
        self.f_size.set(64)
        self.f_size.pack(fill="x", padx=12)
        self.stroke_w = tk.Scale(content, from_=0, to=8, orient="horizontal", bg="#1c1f26", fg="white", highlightthickness=0, command=lambda v: app._update_preview())
        self.stroke_w.set(0)
        self.stroke_w.pack(fill="x", padx=12)

        lbl("СКОРОСТЬ ПЕЧАТИ (0 — 100%)")
        self.speed_sl = tk.Scale(content, from_=0, to=100, orient="horizontal", bg="#1c1f26", fg="#38bdf8", highlightthickness=0)
        self.speed_sl.set(55)
        self.speed_sl.pack(fill="x", padx=12)

        lbl("ЗВУК КЛАВИАТУРЫ")
        self.snd_var = tk.StringVar(value=SOUND_PROFILES[0])
        cb_s = ttk.Combobox(content, textvariable=self.snd_var, values=SOUND_PROFILES, state="readonly")
        cb_s.pack(fill="x", padx=12)
        cb_s.bind("<<ComboboxSelected>>", app._on_snd_change)

        lbl("МОЙ ЗВУК")
        self.custom_sound_drop = tk.Frame(content, bg="#252a33", highlightbackground="#475569", highlightthickness=1, height=76)
        self.custom_sound_drop.pack(fill="x", padx=12, pady=(2, 0))
        self.custom_sound_drop.pack_propagate(False)
        tk.Button(
            self.custom_sound_drop, text="ВЫБРАТЬ АУДИОФАЙЛ",
            bg="#334155", fg="white", activebackground="#475569",
            relief="flat", cursor="hand2", command=app._choose_custom_sound
        ).pack(fill="x", padx=7, pady=(7, 3), ipady=3)
        self.custom_sound_label = tk.Label(
            self.custom_sound_drop, text="или перетащи файл сюда",
            bg="#252a33", fg="#94a3b8", font=("Arial", 8), wraplength=245
        )
        self.custom_sound_label.pack(fill="x", padx=5, pady=(0, 5))
        self.custom_sound_drop.drop_target_register(DND_FILES)
        self.custom_sound_drop.dnd_bind("<<Drop>>", app._on_custom_sound_drop)

        lbl("ВИДЕО / АУДИО ДЛЯ АВТОСУБТИТРОВ")
        self.subtitle_drop = tk.Frame(content, bg="#252a33", highlightbackground="#475569", highlightthickness=1, height=66)
        self.subtitle_drop.pack(fill="x", padx=12, pady=(2, 4))
        self.subtitle_drop.pack_propagate(False)
        tk.Button(self.subtitle_drop, text="ВЫБРАТЬ ВИДЕО / АУДИО",
                  bg="#334155", fg="white", relief="flat", cursor="hand2",
                  command=app._choose_subtitle_media).pack(fill="x", padx=7, pady=(5, 2), ipady=2)
        self.subtitle_file_label = tk.Label(self.subtitle_drop, text="или перетащи файл сюда",
                  bg="#252a33", fg="#94a3b8", font=("Arial", 8), wraplength=245)
        self.subtitle_file_label.pack(fill="x", padx=5, pady=(0, 4))
        self.subtitle_drop.drop_target_register(DND_FILES)
        self.subtitle_drop.dnd_bind("<<Drop>>", app._on_subtitle_media_drop)
        tk.Button(content, text="ВЕРНУТЬСЯ К ОБЫЧНОЙ ПЕЧАТИ",
                  bg="#475569", fg="white", relief="flat",
                  command=app._clear_subtitle_media).pack(fill="x", padx=12, pady=(0, 5))

        lbl("ЯЗЫКИ СУБТИТРОВ")
        from subtitles_engine import WHISPER_LANGUAGES, LANGUAGES
        self.subtitle_source_var = tk.StringVar(value="Автоопределение")
        self.subtitle_source_box = ttk.Combobox(content, textvariable=self.subtitle_source_var,
                    values=list(WHISPER_LANGUAGES.keys()), state="readonly")
        self.subtitle_source_box.pack(fill="x", padx=12, pady=(0, 3))
        self.subtitle_target_var = tk.StringVar(value="Русский")
        self.subtitle_target_box = ttk.Combobox(content, textvariable=self.subtitle_target_var,
                    values=[name for name in LANGUAGES if name != "Автоопределение"],
                    state="readonly")
        self.subtitle_target_box.pack(fill="x", padx=12, pady=(0, 3))
        self.subtitle_translate_var = tk.BooleanVar(value=True)
        tk.Checkbutton(content, text="Переводить на выбранный язык",
                  variable=self.subtitle_translate_var, bg="#1c1f26", fg="white",
                  selectcolor="#0d0f12", activebackground="#1c1f26").pack(anchor="w", padx=12)
        lbl("РЕЖИМ ПОЯВЛЕНИЯ")
        self.subtitle_mode_var = tk.StringVar(value="Каждое слово сразу")
        ttk.Combobox(content, textvariable=self.subtitle_mode_var,
                    values=["Буквы по времени", "Каждое слово сразу", "Фраза (от 3 слов)"],
                    state="readonly").pack(fill="x", padx=12, pady=(0, 3))
        self.subtitle_mute_var = tk.BooleanVar(value=True)
        tk.Checkbutton(content, text="Отключить звук клавиатуры в субтитрах",
                  variable=self.subtitle_mute_var, bg="#1c1f26", fg="white",
                  selectcolor="#0d0f12", activebackground="#1c1f26",
                  wraplength=250, justify="left").pack(anchor="w", padx=12, pady=(2, 4))

        self.hum_var = tk.BooleanVar(value=True)
        tk.Checkbutton(content, text="Живой ритм человека (Humanize)", variable=self.hum_var, bg="#1c1f26", fg="white", selectcolor="#0d0f12", activebackground="#1c1f26").pack(anchor="w", padx=12, pady=(8, 0))
