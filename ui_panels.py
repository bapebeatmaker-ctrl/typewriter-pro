import tkinter as tk
from tkinter import ttk
from tkinterdnd2 import DND_FILES
from kbd_sound import SOUND_PROFILES
from type_render import BADGE_STYLES

class RightControlPanel(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg="#1c1f26")
        self.app = app
        self.ratios = {"9:16 (Shorts 1080x1920)": (1080, 1920), "16:9 (FullHD 1920x1080)": (1920, 1080), "1:1 (Квадрат 1080x1080)": (1080, 1080)}

        def lbl(t):
            tk.Label(self, text=t, bg="#1c1f26", fg="#94a3b8", font=("Arial", 9, "bold")).pack(anchor="w", padx=12, pady=(8, 2))

        lbl("ФОРМАТ КАДРА")
        self.ratio_var = tk.StringVar(value="9:16 (Shorts 1080x1920)")
        cb_r = ttk.Combobox(self, textvariable=self.ratio_var, values=list(self.ratios.keys()), state="readonly")
        cb_r.pack(fill="x", padx=12)
        cb_r.bind("<<ComboboxSelected>>", lambda e: app._update_preview())

        lbl("ПЛАШКА ПОД ТЕКСТОМ")
        self.badge_var = tk.StringVar(value=BADGE_STYLES[2])
        cb_b = ttk.Combobox(self, textvariable=self.badge_var, values=BADGE_STYLES, state="readonly")
        cb_b.pack(fill="x", padx=12)
        cb_b.bind("<<ComboboxSelected>>", lambda e: app._update_preview())

        lbl("ЦВЕТ ТЕКСТА / ПЛАШКИ")
        cf = tk.Frame(self, bg="#1c1f26")
        cf.pack(fill="x", padx=12)
        tk.Button(cf, text="Цвет текста", bg="#2d333f", fg="white", relief="flat", command=app._pick_tcol).pack(side="left", fill="x", expand=True, padx=(0, 3))
        tk.Button(cf, text="Цвет плашки", bg="#2d333f", fg="white", relief="flat", command=app._pick_bcol).pack(side="left", fill="x", expand=True, padx=(3, 0))

        lbl("ПРОЗРАЧНОСТЬ ПЛАШКИ (%)")
        self.b_alpha = tk.Scale(self, from_=10, to=100, orient="horizontal", bg="#1c1f26", fg="white", highlightthickness=0, command=lambda v: app._update_preview())
        self.b_alpha.set(90)
        self.b_alpha.pack(fill="x", padx=12)

        lbl("РАЗМЕР ШРИФТА / ОБВОДКА")
        self.f_size = tk.Scale(self, from_=28, to=130, orient="horizontal", bg="#1c1f26", fg="white", highlightthickness=0, command=lambda v: app._update_preview())
        self.f_size.set(64)
        self.f_size.pack(fill="x", padx=12)
        self.stroke_w = tk.Scale(self, from_=0, to=8, orient="horizontal", bg="#1c1f26", fg="white", highlightthickness=0, command=lambda v: app._update_preview())
        self.stroke_w.set(0)
        self.stroke_w.pack(fill="x", padx=12)

        lbl("СКОРОСТЬ ПЕЧАТИ (0 — 100%)")
        self.speed_sl = tk.Scale(self, from_=0, to=100, orient="horizontal", bg="#1c1f26", fg="#38bdf8", highlightthickness=0)
        self.speed_sl.set(55)
        self.speed_sl.pack(fill="x", padx=12)

        lbl("ЗВУК КЛАВИАТУРЫ")
        self.snd_var = tk.StringVar(value=SOUND_PROFILES[0])
        cb_s = ttk.Combobox(self, textvariable=self.snd_var, values=SOUND_PROFILES, state="readonly")
        cb_s.pack(fill="x", padx=12)
        cb_s.bind("<<ComboboxSelected>>", app._on_snd_change)

        lbl("МОЙ ЗВУК")
        self.custom_sound_drop = tk.Frame(self, bg="#252a33", highlightbackground="#475569", highlightthickness=1, height=76)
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

        self.hum_var = tk.BooleanVar(value=True)
        tk.Checkbutton(self, text="Живой ритм человека (Humanize)", variable=self.hum_var, bg="#1c1f26", fg="white", selectcolor="#0d0f12", activebackground="#1c1f26").pack(anchor="w", padx=12, pady=(8, 0))
