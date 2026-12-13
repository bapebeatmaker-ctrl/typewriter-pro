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
            app._update_preview()
        self.refresh()

    def refresh(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self.badges.clear()
        cat = self.cat_var.get()
        items = self.all_fonts if cat in (FONT_CATS[0], RANSOM_LABEL) else [f for f in self.all_fonts if f["cat"] == cat]
        self.font_items = list(items)
        self.font_buttons = []
        app = getattr(self.winfo_toplevel(), "app_ref", None)
        current_path = getattr(app, "cur_font", {}).get("path") if app else None
        self.selected_index = next((i for i, item in enumerate(self.font_items)
                                    if item.get("path") == current_path), 0)
        for index, f_info in enumerate(self.font_items):
            img = render_font_badge(f_info, width=255, height=34)
            self.badges.append(img)
            btn = tk.Button(self.inner, image=img, bg="#20232a", activebackground="#3b82f6",
                            relief="flat", bd=0, cursor="hand2",
                            highlightthickness=0, highlightbackground="#38bdf8",
                            highlightcolor="#38bdf8",
                            command=lambda i=index: self._choose_index(i))
            btn.pack(fill="x", pady=1)
            btn.bind("<Up>", self._key_up)
            btn.bind("<Down>", self._key_down)
            btn.bind("<Right>", self._to_editor)
            self.font_buttons.append(btn)
        if self.font_buttons:
            self._show_selected_font()

    def _choose_index(self, index):
        if not self.font_buttons:
            return
        index = max(0, min(len(self.font_buttons) - 1, index))
        self.selected_index = index
        self._show_selected_font()
        self.on_select(self.font_items[index])
        self.font_buttons[index].focus_set()
        self.update_idletasks()
        btn = self.font_buttons[index]
        y = btn.winfo_y()
        h = btn.winfo_height()
        inner_h = max(1, self.inner.winfo_height())
        canvas_h = max(1, self.canvas.winfo_height())
        top = self.canvas.canvasy(0)
        if y < top:
            self.canvas.yview_moveto(max(0.0, y / inner_h))
        elif y + h > top + canvas_h:
            self.canvas.yview_moveto(min(1.0, (y + h - canvas_h) / inner_h))

    def _show_selected_font(self):
        for i, button in enumerate(self.font_buttons):
            selected = i == self.selected_index
            button.configure(highlightthickness=2 if selected else 0,
                             highlightbackground="#38bdf8", highlightcolor="#38bdf8",
                             bg="#26384d" if selected else "#20232a")

    def _key_up(self, event=None):
        self._choose_index(self.selected_index - 1)
        return "break"

    def _key_down(self, event=None):
        self._choose_index(self.selected_index + 1)
        return "break"

    def _to_editor(self, event=None):
        app = getattr(self.winfo_toplevel(), "app_ref", None)
        if app is not None:
            app.canvas.focus_set()
        return "break"
