#!/usr/bin/env python3
"""
macros_gui.py — a simple desktop window for the macro tracker.

Two tabs (Him / Her), each with its own daily food log and its own
calorie + macro targets. Inside each tab you switch between:
  * Day  — today's foods + progress bars toward the day's targets
  * Week — the last 7 days of daily totals, a weekly average, and CSV export

Reuses all the logic in macros.py and the same foods.json file, plus a
separate log per person (log_him.json / log_her.json).

Run it with:
    py macros_gui.py
(or just double-click "Macro Tracker.bat")
"""

import csv
import datetime as dt
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import macros as core


PAD = 8


def resolve_food(foods, typed):
    """Return (name, value) for what the user typed, or (None, None)."""
    typed = typed.strip()
    if not typed:
        return None, None
    if typed in foods:
        return typed, foods[typed]
    low = typed.lower()
    ci = [k for k in foods if k.lower() == low]
    if ci:
        return ci[0], foods[ci[0]]
    partial = [k for k in foods if low in k.lower()]
    if len(partial) == 1:
        return partial[0], foods[partial[0]]
    return None, None


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Macro Tracker")
        self.geometry("740x660")
        self.minsize(660, 580)

        self.foods = core.load_foods()

        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=PAD, pady=(PAD, 0))
        ttk.Button(bar, text="New food…", command=self.open_new_food).pack(
            side="left")
        ttk.Label(bar, text=f"Today: {core.today_key()}",
                  foreground="#666").pack(side="right")

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=PAD, pady=PAD)
        self.panes = {}
        for person in ("him", "her"):
            pane = PersonPane(self.nb, self, person)
            self.panes[person] = pane
            self.nb.add(pane, text=core.PROFILES[person]["label"])
        self.nb.bind("<<NotebookTabChanged>>", self._on_tab_changed)

    def _on_tab_changed(self, _event):
        current = self.nb.nametowidget(self.nb.select())
        current.on_show()

    def open_new_food(self):
        NewFoodDialog(self, on_save=self._on_food_saved)

    def _on_food_saved(self, name):
        self.foods = core.load_foods()
        for pane in self.panes.values():
            pane.reload_foods(select=name)


class PersonPane(ttk.Frame):
    def __init__(self, parent, app, person):
        super().__init__(parent, padding=PAD)
        self.app = app
        self.person = person
        self.profile = core.PROFILES[person]
        self.current_date = dt.date.today()

        # Day / Week switch.
        toggle = ttk.Frame(self)
        toggle.pack(fill="x")
        ttk.Label(toggle, text="View:").pack(side="left")
        self.view_var = tk.StringVar(value="day")
        ttk.Radiobutton(toggle, text="Day", variable=self.view_var,
                        value="day", command=self._show_view).pack(side="left",
                                                                    padx=4)
        ttk.Radiobutton(toggle, text="Week", variable=self.view_var,
                        value="week", command=self._show_view).pack(side="left")

        self.day_frame = ttk.Frame(self)
        self.week_frame = ttk.Frame(self)
        self._build_day(self.day_frame)
        self._build_week(self.week_frame)
        self._show_view()

    # ---------- view switching ----------

    def on_show(self):
        """Called when this person's tab becomes visible."""
        self._show_view()

    def _show_view(self):
        if self.view_var.get() == "week":
            self.day_frame.pack_forget()
            self.week_frame.pack(fill="both", expand=True)
            self.refresh_week()
        else:
            self.week_frame.pack_forget()
            self.day_frame.pack(fill="both", expand=True)
            self.refresh_table()
            self.food_box.focus_set()

    # ---------- DAY view ----------

    def _build_day(self, root):
        nav = ttk.Frame(root)
        nav.pack(fill="x", pady=(0, PAD))
        ttk.Button(nav, text="◀", width=3, command=self._prev_day).pack(
            side="left")
        self.date_label = ttk.Label(nav, font=("Segoe UI", 10, "bold"),
                                    width=26, anchor="center")
        self.date_label.pack(side="left", padx=4)
        ttk.Button(nav, text="▶", width=3, command=self._next_day).pack(
            side="left")
        ttk.Button(nav, text="Today", command=self._goto_today).pack(
            side="left", padx=PAD)

        frame = ttk.LabelFrame(root, text="Add what you ate")
        frame.pack(fill="x")
        ttk.Label(frame, text="Food:").grid(row=0, column=0, padx=PAD, pady=PAD,
                                            sticky="w")
        self.food_var = tk.StringVar()
        self.food_box = ttk.Combobox(frame, textvariable=self.food_var,
                                     values=sorted(self.app.foods), width=30)
        self.food_box.grid(row=0, column=1, padx=PAD, pady=PAD, sticky="we")
        self.food_box.bind("<<ComboboxSelected>>", lambda e: self._update_hint())
        self.food_box.bind("<KeyRelease>", lambda e: self._update_hint())

        ttk.Label(frame, text="Amount:").grid(row=0, column=2, padx=(PAD, 0),
                                              pady=PAD, sticky="e")
        self.amount_var = tk.StringVar()
        self.amount_entry = ttk.Entry(frame, textvariable=self.amount_var,
                                      width=8)
        self.amount_entry.grid(row=0, column=3, padx=4, pady=PAD)
        self.amount_entry.bind("<Return>", lambda e: self.add_entry())

        self.hint_var = tk.StringVar(value="grams")
        ttk.Label(frame, textvariable=self.hint_var, foreground="#666",
                  width=13).grid(row=0, column=4, padx=(0, PAD), sticky="w")
        ttk.Button(frame, text="Add", command=self.add_entry).grid(
            row=0, column=5, padx=PAD, pady=PAD)
        frame.columnconfigure(1, weight=1)

        tbl = ttk.Frame(root)
        tbl.pack(fill="both", expand=True, pady=PAD)
        cols = ("food", "amount", "p", "c", "f", "kcal")
        headings = {"food": "Food", "amount": "Amount", "p": "Protein",
                    "c": "Carbs", "f": "Fat", "kcal": "Calories"}
        widths = {"food": 210, "amount": 90, "p": 70, "c": 70, "f": 70,
                  "kcal": 80}
        self.tree = ttk.Treeview(tbl, columns=cols, show="headings",
                                 selectmode="browse")
        for c in cols:
            self.tree.heading(c, text=headings[c])
            self.tree.column(c, width=widths[c],
                             anchor="w" if c in ("food", "amount") else "e")
        self.tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(tbl, orient="vertical", command=self.tree.yview)
        sb.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.bind("<Delete>", lambda e: self.remove_selected())

        self.targets_box = ttk.LabelFrame(root, text="")
        self.targets_box.pack(fill="x")
        box = self.targets_box
        self.bars = {}
        self.value_labels = {}
        rows = [("kcal", "Calories", "kcal"), ("p", "Protein", "g"),
                ("c", "Carbs", "g"), ("f", "Fat", "g")]
        for i, (key, label, unit) in enumerate(rows):
            ttk.Label(box, text=label, width=9).grid(
                row=i, column=0, padx=PAD, pady=4, sticky="w")
            b = ttk.Progressbar(box, length=320, maximum=100)
            b.grid(row=i, column=1, padx=PAD, pady=4, sticky="we")
            self.bars[key] = b
            val = ttk.Label(box, text="", width=20)
            val.grid(row=i, column=2, padx=PAD, pady=4, sticky="w")
            self.value_labels[key] = (val, unit)
        box.columnconfigure(1, weight=1)

        btns = ttk.Frame(root)
        btns.pack(fill="x", pady=(PAD, 0))
        ttk.Button(btns, text="Remove selected",
                   command=self.remove_selected).pack(side="left")
        ttk.Button(btns, text="Clear day",
                   command=self.clear_today).pack(side="left", padx=PAD)

    def _day_key(self):
        return self.current_date.isoformat()

    def _prev_day(self):
        self.current_date -= dt.timedelta(days=1)
        self.refresh_table()

    def _next_day(self):
        if self.current_date < dt.date.today():
            self.current_date += dt.timedelta(days=1)
            self.refresh_table()

    def _goto_today(self):
        self.current_date = dt.date.today()
        self.refresh_table()

    def goto_date(self, date):
        """Jump the Day view to a specific date (used from the Week table)."""
        self.current_date = date
        self.view_var.set("day")
        self._show_view()

    def _update_date_header(self):
        d = self.current_date
        if d == dt.date.today():
            self.date_label["text"] = f"Today · {d:%a, %b %d}"
            when = "Today"
        else:
            self.date_label["text"] = f"{d:%a, %b %d, %Y}"
            when = f"{d:%b %d}"
        self.targets_box["text"] = f"{when} vs target — {self.profile['blurb']}"

    def reload_foods(self, select=None):
        self.food_box.configure(values=sorted(self.app.foods))
        if select:
            self.food_var.set(select)
            self._update_hint()

    def _update_hint(self):
        _name, val = resolve_food(self.app.foods, self.food_var.get())
        if val is None:
            self.hint_var.set("grams")
            return
        unit = core.food_unit(val)
        self.hint_var.set("grams" if unit == "100g" else f"count ({unit})")

    def add_entry(self):
        name, val = resolve_food(self.app.foods, self.food_var.get())
        if val is None:
            messagebox.showwarning(
                "Pick a food",
                "Couldn't find a single matching food.\n\n"
                "Choose one from the dropdown, or add it with “New food…”.")
            return
        raw = self.amount_var.get().strip().replace(",", ".")
        try:
            amount = float(raw)
        except ValueError:
            messagebox.showwarning("Amount", "Enter the amount as a number.")
            return
        if amount <= 0:
            messagebox.showwarning("Amount", "Amount must be greater than 0.")
            return

        unit = core.food_unit(val)
        entry = {"food": name, "amount": amount, "unit": unit,
                 "macros": core.macros_for(val, amount)}
        log = core.load_log(self.person)
        log.setdefault(self._day_key(), []).append(entry)
        core.save_log(log, self.person)

        self.amount_var.set("")
        self.food_var.set("")
        self.refresh_table()
        self.food_box.focus_set()

    def remove_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Remove", "Select a row first.")
            return
        idx = self.tree.index(sel[0])
        log = core.load_log(self.person)
        entries = log.get(self._day_key(), [])
        if 0 <= idx < len(entries):
            entries.pop(idx)
            core.save_log(log, self.person)
            self.refresh_table()

    def clear_today(self):
        when = ("today" if self.current_date == dt.date.today()
                else f"{self.current_date:%b %d}")
        if not messagebox.askyesno(
                "Clear day",
                f"Remove everything logged {when} for "
                f"{self.profile['label']}?"):
            return
        log = core.load_log(self.person)
        log.pop(self._day_key(), None)
        core.save_log(log, self.person)
        self.refresh_table()

    def refresh_table(self):
        self._update_date_header()
        self.tree.delete(*self.tree.get_children())
        log = core.load_log(self.person)
        entries = log.get(self._day_key(), [])
        for e in entries:
            p, c, f, kcal = e["macros"]
            amt = core.amount_label(e["amount"], e.get("unit", "100g"))
            self.tree.insert("", "end", values=(
                e["food"], amt, f"{p:.1f}", f"{c:.1f}", f"{f:.1f}",
                f"{kcal:.0f}"))
        self._update_targets(entries)

    def _update_targets(self, entries):
        p, c, f, kcal = core.totals_for_day(entries)
        current = {"p": p, "c": c, "f": f, "kcal": kcal}
        for key, cur in current.items():
            target = self.profile[key]
            pct = (cur / target * 100) if target else 0
            self.bars[key]["value"] = min(pct, 100)
            label, unit = self.value_labels[key]
            remaining = target - cur
            tail = (f"({remaining:.0f} {unit} left)" if remaining >= 0
                    else f"(over by {-remaining:.0f} {unit})")
            label["text"] = f"{cur:.0f} / {target} {unit}  {tail}"

    # ---------- WEEK view ----------

    def _build_week(self, root):
        top = ttk.Frame(root)
        top.pack(fill="x")
        ttk.Label(top, text=f"Last 7 days — {self.profile['label']}  "
                            f"(double-click a day to edit it)",
                  font=("Segoe UI", 10, "bold")).pack(side="left")
        ttk.Button(top, text="Export CSV…", command=self.export_csv).pack(
            side="right")

        tbl = ttk.Frame(root)
        tbl.pack(fill="both", expand=True, pady=PAD)
        cols = ("date", "p", "c", "f", "kcal", "pct")
        headings = {"date": "Day", "p": "Protein", "c": "Carbs", "f": "Fat",
                    "kcal": "Calories", "pct": "% of kcal target"}
        widths = {"date": 130, "p": 80, "c": 80, "f": 80, "kcal": 90,
                  "pct": 120}
        self.week_tree = ttk.Treeview(tbl, columns=cols, show="headings",
                                      selectmode="none", height=8)
        for c in cols:
            self.week_tree.heading(c, text=headings[c])
            self.week_tree.column(c, width=widths[c],
                                  anchor="w" if c == "date" else "e")
        self.week_tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(tbl, orient="vertical",
                           command=self.week_tree.yview)
        sb.pack(side="right", fill="y")
        self.week_tree.configure(yscrollcommand=sb.set)
        self.week_tree.bind("<Double-1>", self._edit_week_day)

        self.week_summary = tk.StringVar()
        ttk.Label(root, textvariable=self.week_summary,
                  font=("Segoe UI", 11, "bold")).pack(fill="x")

    def _week_days(self):
        today = dt.date.today()
        return [today - dt.timedelta(days=i) for i in range(6, -1, -1)]

    def _edit_week_day(self, event):
        row = self.week_tree.identify_row(event.y)
        if not row:
            return
        idx = self.week_tree.index(row)
        self.goto_date(self._week_days()[idx])

    def refresh_week(self):
        target_kcal = self.profile["kcal"]
        log = core.load_log(self.person)
        self.week_tree.delete(*self.week_tree.get_children())
        logged = []
        for d in self._week_days():
            entries = log.get(d.isoformat(), [])
            p, c, f, kcal = core.totals_for_day(entries)
            label = d.strftime("%a  %b %d")
            if entries:
                pct = f"{kcal / target_kcal * 100:.0f}%" if target_kcal else "—"
                self.week_tree.insert("", "end", values=(
                    label, f"{p:.0f}", f"{c:.0f}", f"{f:.0f}", f"{kcal:.0f}",
                    pct))
                logged.append((p, c, f, kcal))
            else:
                self.week_tree.insert("", "end",
                                      values=(label, "—", "—", "—", "—", "—"))
        if logged:
            n = len(logged)
            ap = sum(x[0] for x in logged) / n
            ac = sum(x[1] for x in logged) / n
            af = sum(x[2] for x in logged) / n
            ak = sum(x[3] for x in logged) / n
            pct = f" ({ak / target_kcal * 100:.0f}% of {target_kcal})" \
                if target_kcal else ""
            self.week_summary.set(
                f"Avg over {n} logged day(s):  {ak:.0f} kcal{pct}   ·   "
                f"P {ap:.0f} g   ·   C {ac:.0f} g   ·   F {af:.0f} g")
        else:
            self.week_summary.set("No days logged in the last 7 days yet.")

    def export_csv(self):
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".csv",
            initialfile=f"macros_{self.person}_"
                        f"{dt.date.today().isoformat()}.csv",
            filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        log = core.load_log(self.person)
        try:
            with open(path, "w", newline="", encoding="utf-8") as fcsv:
                w = csv.writer(fcsv)
                w.writerow(["date", "protein_g", "carbs_g", "fat_g",
                            "calories"])
                for d in self._week_days():
                    p, c, f, kcal = core.totals_for_day(
                        log.get(d.isoformat(), []))
                    w.writerow([d.isoformat(), f"{p:.1f}", f"{c:.1f}",
                                f"{f:.1f}", f"{kcal:.0f}"])
        except OSError as err:
            messagebox.showerror("Export failed", str(err), parent=self)
            return
        messagebox.showinfo("Exported", f"Saved this week to:\n{path}",
                            parent=self)


class NewFoodDialog(tk.Toplevel):
    def __init__(self, parent, on_save):
        super().__init__(parent)
        self.on_save = on_save
        self.title("New food")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.name_var = tk.StringVar()
        self.basis_var = tk.StringVar(value="100g")
        self.unit_var = tk.StringVar(value="piece")
        self.p_var = tk.StringVar()
        self.c_var = tk.StringVar()
        self.f_var = tk.StringVar()
        self.kcal_var = tk.StringVar()

        frm = ttk.Frame(self, padding=PAD)
        frm.pack(fill="both", expand=True)

        ttk.Label(frm, text="Name:").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Entry(frm, textvariable=self.name_var, width=28).grid(
            row=0, column=1, columnspan=2, sticky="we", pady=4)

        ttk.Label(frm, text="Measured per:").grid(row=1, column=0, sticky="w",
                                                  pady=4)
        ttk.Radiobutton(frm, text="100 grams", variable=self.basis_var,
                        value="100g", command=self._toggle_unit).grid(
            row=1, column=1, sticky="w")
        piece_row = ttk.Frame(frm)
        piece_row.grid(row=2, column=1, columnspan=2, sticky="w")
        ttk.Radiobutton(piece_row, text="one", variable=self.basis_var,
                        value="piece", command=self._toggle_unit).pack(
            side="left")
        self.unit_entry = ttk.Entry(piece_row, textvariable=self.unit_var,
                                    width=12, state="disabled")
        self.unit_entry.pack(side="left", padx=4)
        ttk.Label(piece_row, text="(e.g. egg, pot, scoop)",
                  foreground="#666").pack(side="left")

        self.basis_note = ttk.Label(frm, foreground="#666",
                                    text="Enter the values below per 100 g:")
        self.basis_note.grid(row=3, column=0, columnspan=3, sticky="w",
                             pady=(8, 2))

        for i, (label, var) in enumerate([
                ("Protein (g):", self.p_var), ("Carbs (g):", self.c_var),
                ("Fat (g):", self.f_var), ("Calories (kcal):", self.kcal_var)]):
            ttk.Label(frm, text=label).grid(row=4 + i, column=0, sticky="w",
                                            pady=2)
            ttk.Entry(frm, textvariable=var, width=12).grid(
                row=4 + i, column=1, sticky="w", pady=2)
        ttk.Label(frm, text="(leave Calories blank to auto-calculate)",
                  foreground="#666").grid(row=8, column=0, columnspan=3,
                                          sticky="w", pady=(0, 6))

        btns = ttk.Frame(frm)
        btns.grid(row=9, column=0, columnspan=3, sticky="e", pady=(6, 0))
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(
            side="right", padx=4)
        ttk.Button(btns, text="Save", command=self.save).pack(side="right")

        self.bind("<Return>", lambda e: self.save())
        self.bind("<Escape>", lambda e: self.destroy())

    def _toggle_unit(self):
        if self.basis_var.get() == "piece":
            self.unit_entry.configure(state="normal")
            self.basis_note.configure(
                text="Enter the values below per one piece/serving:")
        else:
            self.unit_entry.configure(state="disabled")
            self.basis_note.configure(text="Enter the values below per 100 g:")

    def save(self):
        name = self.name_var.get().strip()
        if not name:
            messagebox.showwarning("Name", "Give the food a name.", parent=self)
            return
        try:
            protein = float(self.p_var.get().strip().replace(",", ".") or 0)
            carbs = float(self.c_var.get().strip().replace(",", ".") or 0)
            fat = float(self.f_var.get().strip().replace(",", ".") or 0)
            kcal_raw = self.kcal_var.get().strip().replace(",", ".")
            kcal = (float(kcal_raw) if kcal_raw
                    else round(protein * 4 + carbs * 4 + fat * 9))
        except ValueError:
            messagebox.showwarning("Numbers",
                                   "Protein, carbs, fat and calories must be "
                                   "numbers.", parent=self)
            return
        unit = "100g" if self.basis_var.get() == "100g" else \
            (self.unit_var.get().strip() or "piece")

        foods = core.load_foods()
        foods[name] = [protein, carbs, fat, kcal, unit]
        core.save_foods(foods)
        self.on_save(name)
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
