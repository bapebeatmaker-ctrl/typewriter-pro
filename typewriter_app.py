import os
import time
import random
import threading
import tkinter as tk
from tkinter import filedialog, colorchooser
from tkinterdnd2 import TkinterDnD
from PIL import Image, ImageTk
import sounddevice as sd
from kbd_sound import SOUND_PROFILES, build_synced_audio
from font_engine import scan_bilingual_fonts
from font_picker import VisualFontPicker
from type_render import BADGE_STYLES, build_typing_timeline, render_frame_2x, export_transparent_video
from ui_panels import RightControlPanel
from subtitle_ui import AutoSubtitleWindow

class TypewriterProApp:
    def __init__(self, root):
        self.root = root
        self.root.app_ref = self
        self.root.title("TYPEWRITER PRO — Кириллица / Латиница + Синхронный Звук")
        self.root.geometry("1140x740")
        self.root.configure(bg="#13151a")
        self.root.resizable(False, False)
        self.fonts = scan_bilingual_fonts() or [{"name": "Arial", "path": "arial.ttf", "cat": "Все"}]
        self.cur_font = self.fonts[0]
        self.text_str = ""
        self.cursor_idx = 0
        self.ransom_seed = random.randint(1, 9999999)
        self.text_col, self.badge_col = (255, 255, 255), (220, 38, 38)
        self.custom_wav, self.playing = None, False
        self.custom_sound_active = False
        self.subtitle_window = None
        self._build_ui()
        self._update_preview()

    def _build_ui(self):
        left = tk.Frame(self.root, bg="#1c1f26")
        left.place(x=14, y=14, width=290, height=712)
        tk.Label(left, text="ШРИФТЫ (RU + EN)", bg="#1c1f26", fg="#94a3b8", font=("Arial", 10, "bold")).pack(anchor="w", padx=10, pady=(10, 2))
        self.picker = VisualFontPicker(left, self.fonts, self._set_font)
        self.picker.pack(fill="both", expand=True)
        mid = tk.Frame(self.root, bg="#181b22", highlightbackground="#2e3440", highlightthickness=2)
        mid.place(x=316, y=14, width=510, height=610)
        tk.Label(mid, text="ТЕКСТ ДЛЯ ПЕЧАТИ — Ctrl+A / Ctrl+V / Delete работают обычно", bg="#181b22", fg="#94a3b8", font=("Arial", 9, "bold")).place(x=8, y=5)
        self.text_editor = tk.Text(mid, wrap="word", undo=True, font=("Arial", 11), bg="#0d0f12", fg="#f8fafc", insertbackground="white", selectbackground="#2563eb", selectforeground="white", relief="flat", padx=8, pady=6)
        self.text_editor.place(x=6, y=27, width=494, height=105)
        self.text_editor.bind("<<Modified>>", self._on_editor_change)
        self.text_editor.edit_modified(False)
        self.canvas = tk.Canvas(mid, bg="#0d0f12", highlightthickness=0)
        self.canvas.place(x=6, y=138, width=494, height=462)
        bot = tk.Frame(self.root, bg="#1c1f26")
        bot.place(x=316, y=634, width=510, height=92)
        self.play_btn = tk.Button(bot, text="▶ PLAY СО ЗВУКОМ", bg="#3b82f6", fg="white", font=("Arial", 10, "bold"), relief="flat", cursor="hand2", command=self.toggle_play)
        self.play_btn.place(x=12, y=12, width=185, height=38)
        tk.Button(bot, text="⚡ RANDOM", bg="#dc2626", fg="white", font=("Arial", 10, "bold"), relief="flat", cursor="hand2", command=self.randomize_all).place(x=207, y=12, width=115, height=38)
        self.save_btn = tk.Button(bot, text="СОХРАНИТЬ MOV (АЛЬФА)", bg="#10b981", fg="white", font=("Arial", 9, "bold"), relief="flat", cursor="hand2", command=self.save_video)
        self.save_btn.place(x=332, y=12, width=166, height=38)
        tk.Button(bot, text="АВТОСУБТИТРЫ", bg="#7c3aed", fg="white", font=("Arial", 9, "bold"),
                  relief="flat", cursor="hand2", command=self.open_auto_subtitles).place(x=12, y=56, width=185, height=28)
        self.status = tk.Label(bot, text="Стрелки ← → ↑ ↓ двигают курсор | ⚡ RANDOM меняет цвета", bg="#1c1f26", fg="#94a3b8", font=("Arial", 8))
        self.status.place(x=207, y=60)
        self.rp = RightControlPanel(self.root, self)
        self.rp.place(x=838, y=14, width=286, height=712)

    def open_auto_subtitles(self):
        if self.subtitle_window is not None and self.subtitle_window.winfo_exists():
            self.subtitle_window.lift()
            return
        self.subtitle_window = AutoSubtitleWindow(self.root, self)

    def _on_editor_change(self, event=None):
        if not self.text_editor.edit_modified():
            return
        self.text_editor.edit_modified(False)
        self.text_str = self.text_editor.get("1.0", "end-1c")
        self.cursor_idx = len(self.text_str)
        if not self.text_str:
            self.ransom_seed = random.randint(1, 9999999)
        self._update_preview()

    def _set_font(self, f_info):
        self.cur_font, self.ransom_seed = f_info, random.randint(1, 9999999)
        self.status.configure(text=f"Шрифт: {f_info['name']}"); self._update_preview()

    def _pick_tcol(self):
        c = colorchooser.askcolor()[0]
        if c: self.text_col = tuple(map(int, c)); self._update_preview()

    def _pick_bcol(self):
        c = colorchooser.askcolor()[0]
        if c: self.badge_col = tuple(map(int, c)); self._update_preview()

    def _on_snd_change(self, e=None):
        self.custom_sound_active = False
        self.rp.custom_sound_label.configure(text="Не выбран — используй кнопку или перетащи файл")
        self.status.configure(text="Выбран встроенный звук клавиатуры")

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

    def _on_key_type(self, e):
        if self.playing: return
        ks = e.keysym
        if ks == "Left": self.cursor_idx = max(0, self.cursor_idx - 1)
        elif ks == "Right": self.cursor_idx = min(len(self.text_str), self.cursor_idx + 1)
        elif ks == "Up": self._move_vert(-1)
        elif ks == "Down": self._move_vert(1)
        elif ks == "Home": nl = self.text_str.rfind("\n", 0, self.cursor_idx); self.cursor_idx = 0 if nl == -1 else nl + 1
        elif ks == "End": nl = self.text_str.find("\n", self.cursor_idx); self.cursor_idx = len(self.text_str) if nl == -1 else nl
        elif ks == "BackSpace" and self.cursor_idx > 0:
            self.text_str = self.text_str[:self.cursor_idx - 1] + self.text_str[self.cursor_idx:]; self.cursor_idx -= 1
            if not self.text_str: self.ransom_seed = random.randint(1, 9999999)
        elif ks == "Delete" and self.cursor_idx < len(self.text_str):
            self.text_str = self.text_str[:self.cursor_idx] + self.text_str[self.cursor_idx + 1:]
        elif ks == "Return":
            self.text_str = self.text_str[:self.cursor_idx] + "\n" + self.text_str[self.cursor_idx:]; self.cursor_idx += 1
        elif e.char and ord(e.char) >= 32:
            if not self.text_str: self.ransom_seed = random.randint(1, 9999999)
            self.text_str = self.text_str[:self.cursor_idx] + e.char + self.text_str[self.cursor_idx:]; self.cursor_idx += 1
        else: return
        self._update_preview()

    def randomize_all(self):
        self.ransom_seed = random.randint(1, 9999999)
        self.custom_sound_active = False
        self.rp.custom_sound_label.configure(text="Не выбран — используй кнопку или перетащи файл")
        if self.rp.badge_var.get() != "Вырезки из газет (Ransom Note)":
            self.cur_font = random.choice(self.fonts); self.rp.badge_var.set(random.choice(BADGE_STYLES)); self.rp.snd_var.set(random.choice(SOUND_PROFILES[:-1]))
        self.rp.speed_sl.set(random.randint(35, 85))
        self.text_col = random.choice([(255, 255, 255), (255, 230, 0), (56, 189, 248)])
        self.badge_col = random.choice([(220, 38, 38), (15, 23, 42), (37, 99, 235), (124, 58, 237), (16, 185, 129)])
        self.status.configure(text=f"Рандом #{self.ransom_seed % 1000}: {self.rp.badge_var.get()}"); self._update_preview()
        if not self.playing: self.toggle_play()

    def _get_cfg(self):
        w, h = self.rp.ratios.get(self.rp.ratio_var.get(), (1080, 1920))
        return {"w": w, "h": h, "font_path": self.cur_font["path"], "font_size": self.rp.f_size.get(), "text_col": self.text_col, "badge_idx": BADGE_STYLES.index(self.rp.badge_var.get()), "badge_col": self.badge_col, "badge_alpha": self.rp.b_alpha.get(), "stroke": self.rp.stroke_w.get(), "speed": self.rp.speed_sl.get(), "humanize": self.rp.hum_var.get(), "sound_idx": len(SOUND_PROFILES) if self.custom_sound_active and self.custom_wav else SOUND_PROFILES.index(self.rp.snd_var.get()), "custom_wav": self.custom_wav, "seed": self.ransom_seed}

    def _update_preview(self, vis_txt=None, c_pos=None, cursor=True):
        cfg = self._get_cfg()
        im = render_frame_2x(cfg["w"], cfg["h"], self.text_str if vis_txt is None else vis_txt, self.cursor_idx if c_pos is None else c_pos, cursor, cfg["font_path"], cfg["font_size"], cfg["text_col"], cfg["badge_idx"], cfg["badge_col"], cfg["badge_alpha"], cfg["stroke"], seed=cfg["seed"])
        im.thumbnail((480, 580), Image.Resampling.BILINEAR)
        self.tk_img = ImageTk.PhotoImage(Image.alpha_composite(Image.new("RGBA", im.size, (26, 30, 38, 255)), im))
        self.canvas.delete("all"); self.canvas.create_image(247, 231, image=self.tk_img, anchor="center")

    def toggle_play(self):
        if self.playing: self.playing = False; sd.stop(); self.play_btn.configure(text="▶ PLAY СО ЗВУКОМ"); self._update_preview(); return
        if not self.text_str.strip():
            self.status.configure(text="Сначала введи или вставь текст для печати")
            return
        cfg, txt = self._get_cfg(), self.text_str
        events, total_dur = build_typing_timeline(txt, cfg["speed"], cfg["humanize"])
        audio = build_synced_audio(events, total_dur, cfg["sound_idx"], cfg["custom_wav"], sr=48000)
        self.playing = True; self.play_btn.configure(text="■ СТОП"); sd.play(audio, 48000); t0 = time.perf_counter()
        def step():
            if not self.playing: return
            el = time.perf_counter() - t0
            if el >= total_dur: self.playing = False; self.play_btn.configure(text="▶ PLAY СО ЗВУКОМ"); self._update_preview(); return
            cnt = sum(1 for ev_t, _ in events if ev_t <= el)
            self._update_preview(txt[:cnt], cnt, cursor=(int(el * 2.5) % 2 == 0)); self.root.after(30, step)
        step()

    def save_video(self):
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
