import random
import tkinter as tk
from tkinter import ttk
from font_engine import FONT_CATS, render_font_badge

RANSOM_LABEL = "Газетные вырезки (Ransom Note)"

class VisualFontPicker(tk.Frame):
    def __init__(self, parent, fonts_list, on_select):
        super().__init__(parent, bg="#1c1f26")
        self.all_fonts = fonts_list
        self.on_select = on_select
        self.badges = []

        cats = [FONT_CATS[0], RANSOM_LABEL] + FONT_CATS[1:]
        self.cat_var = tk.StringVar(value=cats[0])
        cb = ttk.Combobox(self, textvariable=self.cat_var, values=cats, state="readonly")
        cb.pack(fill="x", padx=6, pady=(6, 4))
        cb.bind("<<ComboboxSelected>>", self._on_cat_change)

        wrap = tk.Frame(self, bg="#1c1f26")
        wrap.pack(fill="both", expand=True, padx=6, pady=4)
        self.canvas = tk.Canvas(wrap, bg="#14171d", highlightthickness=0)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg="#14171d")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.inner_window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.canvas.bind("<Configure>", self._fit_inner_width)
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.inner.bind("<MouseWheel>", self._on_mousewheel)
        self.refresh()

    def _fit_inner_width(self, event):
        self.canvas.itemconfigure(self.inner_window, width=event.width)

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-event.delta / 120), "units")
        return "break"

    def _on_cat_change(self, e=None):
        cat = self.cat_var.get()
        app = getattr(self.winfo_toplevel(), "app_ref", None)
        if cat == RANSOM_LABEL and app is not None:
            app.ransom_seed = random.randint(1, 9999999)
            app.rp.badge_var.set("Вырезки из газет (Ransom Note)")
            app.rp.snd_var.set("Газета: Хруст и отрыв")
            app._update_preview()
        self.refresh()

    def refresh(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self.badges.clear()
        cat = self.cat_var.get()
        items = self.all_fonts if cat in (FONT_CATS[0], RANSOM_LABEL) else [f for f in self.all_fonts if f["cat"] == cat]
        for f_info in items:
            img = render_font_badge(f_info, width=255, height=34)
            self.badges.append(img)
            btn = tk.Button(self.inner, image=img, bg="#20232a", activebackground="#3b82f6",
                            relief="flat", bd=0, cursor="hand2", command=lambda fi=f_info: self.on_select(fi))
            btn.pack(fill="x", pady=1)
