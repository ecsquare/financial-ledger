"""The desktop window."""
import calendar
import datetime as dt
import sqlite3
from decimal import Decimal
from pathlib import Path

from .calc import balance_on, category_totals, monthly_totals, rows_with_balance, up_to
from .currency import CURRENCIES, is_amount_so_far, money, plain
from .data import (CAT_ICONS, CATEGORIES, DB_PATH, METHODS, connect, delete, get_currency, get_entry,
                   get_repeats, is_empty, parse_date, post_due, reset, save, set_currency, write_csv)


def run_app():
    import time
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from tkinter import font as tkfont

    # modern desktop: neutral macOS-like greys, white cards, burgundy accent; green kept for money in
    BG, CARD, SHEET = "#F5F5F7", "#FFFFFF", "#FFFFFF"
    TEXT, MUTED = "#1D1D1F", "#6E6E73"
    ACCENT, ACCENT_DARK, HOVER, PICKED = "#7B1E3A", "#5E142B", "#EBEBEF", "#F3E1E7"
    GREEN, RED, RULE, RULE2 = "#1F7A3A", "#C4161C", "#E5E5EA", "#D1D1D6"

    db = connect()
    currency = {"code": get_currency(db)}

    def cash(amount):
        return money(amount, currency["code"])

    def counted_rows():
        """What the cards and the spending chart add up: the current view, up to today."""
        return up_to(rows_with_balance(db, month_key(), search_var.get()), dt.date.today())

    root = tk.Tk()
    FONT = FIG = tkfont.nametofont("TkDefaultFont").actual("family")  # the OS UI font (SF on macOS)
    MOD = "Command" if root.tk.call("tk", "windowingsystem") == "aqua" else "Control"
    KEY = "⌘" if MOD == "Command" else "Ctrl+"
    root.title("Financial Ledger")
    root.geometry("1250x780")
    root.minsize(1140, 750)  # room for the top bar, and for every field in the form
    root.configure(bg=BG)
    root.option_add("*Font", (FONT, 12))
    root.option_add("*TCombobox*Listbox.font", (FONT, 11))
    root.option_add("*TCombobox*Listbox.background", SHEET)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)

    st = ttk.Style()
    st.theme_use("clam")
    flat = dict(bordercolor=RULE2, lightcolor=BG, darkcolor=BG, relief="flat")
    st.configure(".", font=(FONT, 12), background=BG, foreground=TEXT, focuscolor=ACCENT)
    st.configure("Card.TFrame", background=CARD, relief="solid", borderwidth=1,
                 bordercolor=RULE, lightcolor=RULE, darkcolor=RULE)
    st.configure("Card.TLabel", background=CARD)
    st.configure("Muted.TLabel", background=CARD, foreground=MUTED, font=(FONT, 11))
    st.configure("Title.TLabel", background=CARD, font=(FIG, 13, "bold"))
    st.configure("Value.TLabel", background=CARD, font=(FIG, 18, "bold"))
    st.configure("Month.TLabel", background=BG, font=(FIG, 15, "bold"))
    st.configure("Msg.TLabel", background=CARD, font=(FONT, 11))

    # rounded corners: ttk has no border-radius, so fields and buttons are drawn from SVG images
    # (Tk 9 renders SVG natively). `under` is the parent's colour, baked into the corners.
    imgs = []  # Tk frees an image once Python drops its last reference

    def rounded(fill, stroke, under):
        imgs.append(tk.PhotoImage(format="svg", data=(
            '<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22">'  # image size = min widget size
            f'<rect width="22" height="22" fill="{under}"/><rect x="0.75" y="0.75" width="20.5" '
            f'height="20.5" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/></svg>')))
        return imgs[-1]

    def round_element(name, fill, stroke, under, hover=None, pad=(10, 6)):
        states = [("focus", rounded(fill, ACCENT, under))]
        if hover:
            states.insert(0, ("active", rounded(hover, hover if stroke == fill else stroke, under)))
        st.element_create(name, "image", rounded(fill, stroke, under), *states,
                          border=10, padding=pad, sticky="nsew")

    def inner(kind, *extra):
        return [*extra, (f"{kind}.padding", {"sticky": "nsew", "children": [
            (f"{kind}.{'label' if kind == 'Button' else 'textarea'}", {"sticky": "nsew"})]})]

    arrow = ("Combobox.downarrow", {"side": "right", "sticky": "ns"})
    for under, prefix in ((CARD, ""), (BG, "Search.")):
        round_element(f"{prefix}rfield", SHEET, RULE2, under)
        st.layout(f"{prefix}TEntry", [(f"{prefix}rfield", {"sticky": "nsew", "children": inner("Entry")})])
        st.layout(f"{prefix}TCombobox",
                  [(f"{prefix}rfield", {"sticky": "nsew", "children": inner("Combobox", arrow)})])
    for w in ("TEntry", "TCombobox", "Search.TEntry"):
        st.configure(w, padding=0, fieldbackground=SHEET, background=SHEET, bordercolor=SHEET,
                     lightcolor=SHEET, darkcolor=SHEET, arrowcolor=MUTED)

    def round_button(style, fill, hover, under, stroke=None):
        el = style.replace(".", "_") + "_bg"
        round_element(el, fill, stroke or fill, under, hover=hover, pad=(12, 5))
        st.layout(style, [(el, {"sticky": "nsew", "children": inner("Button")})])

    st.configure("TButton", padding=0, font=(FONT, 11), background=BG)
    round_button("TButton", BG, HOVER, BG, stroke=RULE2)
    round_button("Card.TButton", CARD, RULE, CARD, stroke=RULE2)
    st.configure("TCheckbutton", background=BG, indicatorbackground=SHEET, indicatorforeground=ACCENT)
    st.map("TCheckbutton", background=[("active", BG)])
    st.configure("Card.TCheckbutton", background=CARD)
    st.map("Card.TCheckbutton", background=[("active", CARD)])
    st.configure("Nav.TButton", font=(FIG, 14))
    round_button("Nav.TButton", BG, HOVER, BG)
    st.configure("Primary.TButton", font=(FONT, 12, "bold"), padding=6, foreground="white")
    round_button("Primary.TButton", ACCENT, ACCENT_DARK, CARD)
    for name, color in (("Expense", RED), ("Income", GREEN)):
        st.configure(f"{name}On.TButton", font=(FONT, 11, "bold"), padding=1, foreground="white")
        round_button(f"{name}On.TButton", color, color, CARD)
    st.configure("Off.TButton", font=(FONT, 11), padding=1, foreground=MUTED)
    round_button("Off.TButton", CARD, RULE, CARD, stroke=RULE2)
    st.configure("Danger.TButton", foreground=RED)
    round_button("Danger.TButton", CARD, RULE, CARD, stroke=RULE2)
    st.configure("Treeview", rowheight=28, background=SHEET, fieldbackground=SHEET, foreground=TEXT,
                 borderwidth=0, font=(FONT, 12))
    st.configure("Treeview.Heading", font=(FONT, 11, "bold"), background=BG, foreground=MUTED,
                 padding=(8, 6), relief="flat", borderwidth=1, bordercolor=RULE,
                 lightcolor=BG, darkcolor=RULE)
    st.map("Treeview.Heading", background=[("active", HOVER)])
    st.map("Treeview", background=[("selected", PICKED)], foreground=[("selected", TEXT)])
    st.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])  # drop the sunken border
    st.configure("Vertical.TScrollbar", background=CARD, troughcolor=SHEET, arrowcolor=MUTED,
                 **{**flat, "bordercolor": SHEET, "lightcolor": CARD, "darkcolor": CARD})
    st.configure("TNotebook", background=BG, borderwidth=0, tabmargins=0)
    st.configure("TNotebook.Tab", padding=(12, 5), font=(FONT, 12), background=BG,
                 foreground=MUTED, bordercolor=RULE, lightcolor=BG)
    st.map("TNotebook.Tab", background=[("selected", SHEET)], foreground=[("selected", ACCENT)],
           lightcolor=[("selected", SHEET)])

    today = dt.date.today()
    view = {"year": today.year, "month": today.month, "edit_id": None}
    all_time = tk.BooleanVar(value=False)
    repeat = tk.BooleanVar(value=False)
    search_var = tk.StringVar()
    f = {k: tk.StringVar() for k in ("date", "description", "category", "method", "kind", "amount", "notes")}

    def month_key():
        return "All" if all_time.get() else f"{view['year']:04d}-{view['month']:02d}"

    # ---- top bar: month navigation, search, export ----
    top = ttk.Frame(root, padding=(16, 12, 16, 4))
    top.pack(fill="x")

    def shift_month(step):
        all_time.set(False)
        m = view["month"] + step
        view["year"] += (m - 1) // 12
        view["month"] = (m - 1) % 12 + 1
        refresh()

    ttk.Button(top, text="‹", style="Nav.TButton", width=2, command=lambda: shift_month(-1)).pack(side="left")
    month_lbl = ttk.Label(top, style="Month.TLabel", width=15, anchor="center")
    month_lbl.pack(side="left", padx=4)
    ttk.Button(top, text="›", style="Nav.TButton", width=2, command=lambda: shift_month(1)).pack(side="left")
    ttk.Button(top, text="This month", width=10, command=lambda: (view.update(year=today.year, month=today.month),
                                                        all_time.set(False), refresh())).pack(side="left", padx=(12, 4))
    ttk.Checkbutton(top, text="Show all time", variable=all_time, command=lambda: refresh()).pack(side="left", padx=8)

    def export_csv():
        path = filedialog.asksaveasfilename(parent=root, defaultextension=".csv",
                                            initialfile=f"ledger-{month_key()}.csv")
        if not path:
            return
        try:
            write_csv(path, rows_with_balance(db, month_key(), search_var.get()), currency["code"])
        except OSError as e:
            messagebox.showerror("Export failed", f"The file could not be saved.\n\n{e}", parent=root)
            return
        flash(f"Exported to {Path(path).name}", GREEN)

    def reset_ledger():
        entries = rows_with_balance(db)  # everything, whatever month or search is showing
        repeats = db.execute("SELECT count(*) FROM rule").fetchone()[0]
        if not entries and not repeats:
            flash("The ledger is already empty", MUTED)
            return
        now = dt.datetime.now()
        path = filedialog.asksaveasfilename(parent=root, title="Save all your entries before resetting",
                                            defaultextension=".csv", initialfile=f"ledger-all-{now:%Y-%m-%d}.csv")
        if not path:
            return
        backup = DB_PATH.with_name(f"ledger-backup-{now:%Y-%m-%d-%H%M%S}.db")
        try:
            write_csv(path, entries, currency["code"])
            if not messagebox.askyesno(
                    "Reset ledger", f"Your entries were saved to {Path(path).name}.\n\n"
                    f"Erase all {len(entries)} entries and {repeats} monthly repeats, and start from zero?\n\n"
                    f"A backup will be kept in the app folder as {backup.name}.",
                    icon="warning", default="no", parent=root):
                flash("Nothing was erased. Your CSV was saved.", MUTED)
                return
            reset(db, backup)
        except (OSError, sqlite3.Error) as e:
            messagebox.showerror("Reset failed", f"The reset did not finish.\n\n{e}", parent=root)
            return
        all_time.set(False)
        view.update(year=now.year, month=now.month)
        search_var.set("")
        reset_form()
        refresh()
        flash("Ledger reset. You can choose another currency before your first entry.", GREEN)

    # packed from the right, search last, so a narrow window shortens the search box and nothing else
    ttk.Button(top, text="Export CSV", width=10, command=export_csv).pack(side="right")
    hide_btn = ttk.Button(top, width=5)
    hide_btn.pack(side="right", padx=8)
    cur_box = ttk.Combobox(top, values=list(CURRENCIES), width=5, state="readonly", style="Search.TCombobox")
    cur_box.set(currency["code"])
    cur_box.pack(side="right")

    def pick_currency(_):
        try:
            set_currency(db, cur_box.get())
        except ValueError as e:
            flash(str(e), RED)
        currency["code"] = get_currency(db)
        cur_box.set(currency["code"])
        cur_box.selection_clear()
        refresh()

    def explain_lock(_):
        if str(cur_box.cget("state")) == "disabled":
            flash("The currency is fixed once you have entries. Reset the ledger to change it.", MUTED)

    cur_box.bind("<<ComboboxSelected>>", pick_currency)
    cur_box.bind("<Button-1>", explain_lock)
    ttk.Label(top, text="Currency", foreground=MUTED, font=(FONT, 11)).pack(side="right", padx=(0, 4))
    search_entry = ttk.Entry(top, textvariable=search_var, width=24, style="Search.TEntry")
    ttk.Label(top, text="Search", foreground=MUTED, font=(FONT, 11)).pack(side="left", padx=(4, 4))
    search_entry.pack(side="left", fill="x", expand=True, padx=(0, 12))

    # ---- summary cards ----
    cards = ttk.Frame(root, padding=(16, 8))
    cards.pack(fill="x")
    card_vals = {}
    for i, (key, title) in enumerate((("income", "Money in"), ("expense", "Money out"),
                                      ("net", "Left over"), ("balance", "Balance today"))):
        c = ttk.Frame(cards, style="Card.TFrame", padding=(14, 8))
        c.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 10, 0))
        cards.columnconfigure(i, weight=1)
        ttk.Label(c, text=title, style="Muted.TLabel").pack(anchor="w")
        card_vals[key] = ttk.Label(c, text="0.00", style="Value.TLabel")
        card_vals[key].pack(anchor="w")

    body = ttk.Frame(root, padding=(16, 8, 16, 16))
    body.pack(fill="both", expand=True)

    # ---- left: the form ----
    form = ttk.Frame(body, style="Card.TFrame", padding=(18, 14))
    form.pack(side="left", fill="y")
    # packed first at the bottom so the Save button keeps its space when the window is short
    actions = ttk.Frame(form, style="Card.TFrame")
    actions.pack(side="bottom", fill="x", pady=(8, 0))
    form_title = ttk.Label(form, text="Add a transaction", style="Title.TLabel")
    form_title.pack(anchor="w", pady=(0, 8))

    kind_row = ttk.Frame(form, style="Card.TFrame")
    kind_row.pack(fill="x", pady=(0, 8))
    kind_btns = {}

    def set_kind(kind):
        f["kind"].set(kind)
        for k, b in kind_btns.items():
            b.configure(style=f"{k}On.TButton" if k == kind else "Off.TButton")
        save_btn.configure(text="Save changes" if view["edit_id"] else f"Save {kind.lower()}")

    for k, label in (("Expense", "−  Expense"), ("Income", "+  Income")):
        kind_btns[k] = ttk.Button(kind_row, text=label, command=lambda k=k: set_kind(k))
        kind_btns[k].pack(side="left", expand=True, fill="x", padx=(0, 4) if k == "Expense" else (4, 0))

    def field(label, widget, parent=form):
        ttk.Label(parent, text=label, style="Muted.TLabel").pack(anchor="w")
        widget.pack(fill="x", pady=(2, 8))
        return widget

    amount_entry = field("Amount", ttk.Entry(form, textvariable=f["amount"], font=(FIG, 14), width=20))

    def check_amount(text):
        ok = is_amount_so_far(text, currency["code"])
        if not ok:
            flash(f"Amount takes numbers only, with up to {CURRENCIES[currency['code']]} decimals.", MUTED)
        return ok

    def comma_is_point(e):  # many keyboards use a comma for decimals
        if e.char == ",":
            if amount_entry.selection_present():
                amount_entry.delete("sel.first", "sel.last")
            amount_entry.insert("insert", ".")
            return "break"

    amount_entry.configure(validate="key", validatecommand=(root.register(check_amount), "%P"))
    amount_entry.bind("<Key>", comma_is_point)
    desc_entry = field("What was it?", ttk.Entry(form, textvariable=f["description"]))
    cat_box = field("Category", ttk.Combobox(form, textvariable=f["category"], values=CATEGORIES))

    ttk.Label(form, text="Date (YYYY-MM-DD)", style="Muted.TLabel").pack(anchor="w")
    date_row = ttk.Frame(form, style="Card.TFrame")
    date_row.pack(fill="x", pady=(2, 8))
    ttk.Entry(date_row, textvariable=f["date"], width=12).pack(side="left", fill="x", expand=True)
    ttk.Button(date_row, text="Today", style="Card.TButton", command=lambda: f["date"].set(dt.date.today().isoformat())
               ).pack(side="left", padx=(6, 0))
    ttk.Button(date_row, text="Yesterday", style="Card.TButton",
               command=lambda: f["date"].set((dt.date.today() - dt.timedelta(days=1)).isoformat())
               ).pack(side="left", padx=(4, 0))

    pair = ttk.Frame(form, style="Card.TFrame")  # side by side to keep the form short
    pair.pack(fill="x")
    left, right = (ttk.Frame(pair, style="Card.TFrame") for _ in range(2))
    left.pack(side="left", fill="x", expand=True, padx=(0, 4))
    right.pack(side="left", fill="x", expand=True, padx=(4, 0))
    method_box = field("Paid with", ttk.Combobox(left, textvariable=f["method"], values=METHODS, width=12),
                       left)
    notes_entry = field("Notes", ttk.Entry(right, textvariable=f["notes"], width=12), right)

    ttk.Checkbutton(actions, text="Repeat every month (e.g. salary, rent)", variable=repeat,
                    style="Card.TCheckbutton").pack(anchor="w", pady=(0, 4))
    msg = ttk.Label(actions, text="", style="Msg.TLabel", wraplength=300)
    msg.pack(anchor="w", pady=(0, 6))
    save_btn = ttk.Button(actions, style="Primary.TButton")
    save_btn.pack(fill="x")
    sub_row = ttk.Frame(actions, style="Card.TFrame")
    sub_row.pack(fill="x", pady=(8, 0))
    cancel_btn = ttk.Button(sub_row, text="Cancel", style="Card.TButton")
    del_btn = ttk.Button(sub_row, text="Delete", style="Danger.TButton")
    ttk.Label(actions, text=f"Click a row to edit · Enter saves · Esc cancels\n{KEY}N new · {KEY}F search · {KEY}L hide/show",
              style="Muted.TLabel", wraplength=300).pack(anchor="w", pady=(8, 0))

    flash_job = {"id": None}

    def flash(text, color):
        msg.configure(text=text, foreground=color)
        if flash_job["id"]:
            root.after_cancel(flash_job["id"])
        flash_job["id"] = root.after(4000, lambda: msg.configure(text=""))

    def reset_form(*_):
        view["edit_id"] = None
        kind = f["kind"].get() or "Expense"
        for v in f.values():
            v.set("")
        f["date"].set(dt.date.today().isoformat())
        repeat.set(False)
        form_title.configure(text="Add a transaction")
        cancel_btn.pack_forget()
        del_btn.pack_forget()
        set_kind(kind)
        if tree.selection():
            tree.selection_remove(*tree.selection())
        amount_entry.focus_set()

    def submit(*_):
        if root.focus_get() is search_entry:
            return
        try:
            save(db, {k: v.get() for k, v in f.items()}, view["edit_id"], repeat.get())
        except ValueError as e:
            flash(str(e), RED)
            return
        saved = parse_date(f["date"].get())
        if not all_time.get():  # jump to the month the entry landed in, so it's visible
            view["year"], view["month"] = int(saved[:4]), int(saved[5:7])
        flash("✨ Saved! It will repeat every month." if repeat.get()
              else f"✨ Saved. It counts from {saved}." if saved > dt.date.today().isoformat()
              else "✨ Saved!", GREEN)
        reset_form()
        refresh()

    def remove(*_):
        ids = [int(i) for i in tree.selection()] or ([view["edit_id"]] if view["edit_id"] else [])
        if not ids:
            return
        if messagebox.askyesno("Delete", f"Delete {len(ids)} transaction(s)? This can't be undone.", parent=root):
            for i in ids:
                delete(db, i)
            reset_form()
            refresh()
            flash("Deleted", MUTED)

    save_btn.configure(command=submit)
    cancel_btn.configure(command=reset_form)
    del_btn.configure(command=remove)

    # ---- right: list + chart ----
    tabs = ttk.Notebook(body)
    tabs.pack(side="left", fill="both", expand=True, padx=(16, 0))

    cols = [("date", "Date", 100, "w"), ("description", "Description", 180, "w"),
            ("category", "Category", 150, "w"), ("amount", "Amount", 110, "e"),
            ("balance", "Balance", 110, "e"), ("method", "Paid with", 110, "w"), ("notes", "Notes", 140, "w")]
    lf = ttk.Frame(tabs)
    tree = ttk.Treeview(lf, columns=[c[0] for c in cols], show="headings", selectmode="extended")
    for key, title, w, anchor in cols:
        tree.heading(key, text=title, anchor=anchor)
        tree.column(key, width=w, minwidth=60, anchor=anchor, stretch=key in ("description", "notes"))
    lbar = ttk.Frame(lf, padding=(10, 8))
    lbar.pack(side="bottom", fill="x")
    ttk.Label(lbar, text="Grey = upcoming, not counted yet", foreground=MUTED, font=(FONT, 11)).pack(side="left")
    ttk.Button(lbar, text="Reset…", style="Danger.TButton", command=reset_ledger).pack(side="right")
    sb = ttk.Scrollbar(lf, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=sb.set)
    tree.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    tree.tag_configure("Income", foreground=GREEN)
    tree.tag_configure("Expense", foreground=RED)
    tree.tag_configure("upcoming", foreground=MUTED)
    tree.tag_configure("stripe", background="#FAFAFC")
    empty = tk.Canvas(lf, bg=SHEET, highlightthickness=0, width=340, height=170)
    coins = [empty.create_text(150 + 20 * i, 0, text="🪙", font=(FONT, 16)) for i in range(3)]
    empty.create_text(170, 130, text="Nothing here yet.\nAdd your first transaction on the left.",
                      fill=MUTED, font=(FONT, 13), justify="center")

    def bob(t=0):
        if empty.winfo_ismapped():
            for i, c in enumerate(coins):
                empty.coords(c, 150 + 20 * i, (t * 3 + i * 27) % 85)
        root.after(40, bob, t + 1)

    bob()
    tabs.add(lf, text="Transactions")

    chart = tk.Canvas(tabs, bg=SHEET, highlightthickness=0)
    tabs.add(chart, text="Spending")

    trend = tk.Canvas(tabs, bg=SHEET, highlightthickness=0)
    tabs.add(trend, text="Over time")

    rf = ttk.Frame(tabs)
    rcols = [("day", "Day of month", 110, "w"), ("description", "Description", 220, "w"),
             ("category", "Category", 170, "w"), ("amount", "Amount", 120, "e"), ("next", "Next on", 110, "w")]
    rtree = ttk.Treeview(rf, columns=[c[0] for c in rcols], show="headings", selectmode="extended")
    for key, title, w, anchor in rcols:
        rtree.heading(key, text=title, anchor=anchor)
        rtree.column(key, width=w, minwidth=60, anchor=anchor, stretch=key == "description")
    rtree.tag_configure("Income", foreground=GREEN)
    rtree.tag_configure("Expense", foreground=RED)
    rbar = ttk.Frame(rf, padding=(10, 8))
    rbar.pack(side="bottom", fill="x")
    ttk.Label(rbar, text="Tick “Repeat every month” when saving to add one. Past entries stay.",
              foreground=MUTED, font=(FONT, 11)).pack(side="left")

    def stop_repeats():
        ids = rtree.selection()
        if ids and messagebox.askyesno("Stop repeating", f"Stop {len(ids)} repeat(s)? "
                                       "Entries already added stay in the ledger.", parent=root):
            db.executemany("DELETE FROM rule WHERE id=?", [(int(i),) for i in ids])
            db.commit()
            refresh()

    ttk.Button(rbar, text="Stop repeating", style="Danger.TButton", command=stop_repeats).pack(side="right")
    rtree.pack(fill="both", expand=True)
    tabs.add(rf, text="Recurring")

    # ---- privacy: sheet + totals start hidden, toggled from the top bar ----
    private = tk.BooleanVar(value=True)
    cover = ttk.Label(body, text=f"Hidden for privacy\n\nClick “Show” or press {KEY}L to view",
                      style="Muted.TLabel", anchor="center", justify="center", font=(FONT, 13))

    def toggle_private():
        private.set(not private.get())
        apply_private()

    def apply_private():
        for w in (amount_entry, desc_entry, cat_box, method_box, notes_entry):
            w.configure(show="•" if private.get() else "")
        if private.get():
            reset_form()  # an open edit would show the amount in the form
            cover.place(in_=tabs, relwidth=1, relheight=1)
            cover.lift()
            hide_btn.configure(text="Show")
        else:
            cover.place_forget()
            hide_btn.configure(text="Hide")
        refresh()

    hide_btn.configure(command=toggle_private)

    def on_select(_):
        sel = tree.selection()
        if len(sel) != 1:
            return
        r = get_entry(db, int(sel[0]))
        for k, v in zip(("date", "description", "category", "method"), r):
            f[k].set(v)
        f["amount"].set(plain(r[5], currency["code"]))
        f["notes"].set(r[6])
        view["edit_id"] = int(sel[0])
        form_title.configure(text="Edit transaction")
        cancel_btn.pack(side="left", expand=True, fill="x", padx=(0, 4))
        del_btn.pack(side="left", expand=True, fill="x", padx=(4, 0))
        set_kind(r[4])

    tree.bind("<<TreeviewSelect>>", on_select)
    tree.bind("<Delete>", remove)
    tree.bind("<BackSpace>", remove)
    root.bind("<Return>", submit)
    root.bind("<Escape>", reset_form)
    root.bind(f"<{MOD}-n>", reset_form)
    root.bind(f"<{MOD}-f>", lambda e: (search_entry.focus_set(), search_entry.select_range(0, "end")))
    root.bind(f"<{MOD}-l>", lambda e: toggle_private())

    chart_job = {"id": None}

    def draw_chart(rows, animate=False):
        if chart_job["id"]:
            root.after_cancel(chart_job["id"])
            chart_job["id"] = None
        chart.delete("all")
        w = max(chart.winfo_width(), 400)
        tot = sorted(((c, v) for (k, c), v in category_totals(rows).items() if k == "Expense"),
                     key=lambda x: -x[1])
        if not tot:
            chart.create_text(w / 2, 80, text="No expenses in this period.", fill=MUTED, font=(FONT, 13))
            return
        total, top_v = sum(v for _, v in tot), tot[0][1]
        chart.create_text(24, 26, anchor="w", text=f"Spending by category — {cash(total)} in total",
                          font=(FIG, 14, "bold"), fill=TEXT)
        label_w, bar_x, bar_max = 210, 234, max(w - 234 - 170, 100)
        palette = ["#7B1E3A", "#94354F", "#AD5269", "#C47A8B", "#D9A5B0"]
        bars = []
        for i, (cat, v) in enumerate(tot):
            y = 66 + i * 34
            chart.create_text(24 + label_w - 8, y, anchor="e", text=f"{cat}  {CAT_ICONS.get(cat, '📦')}",
                              font=(FONT, 12), fill=TEXT)
            chart.create_rectangle(bar_x, y - 10, bar_x + bar_max, y + 10, fill=CARD, outline="")
            full = max(bar_max * float(v / top_v), 3)
            bar = chart.create_rectangle(bar_x, y - 10, bar_x + (3 if animate else full), y + 10,
                                         fill=palette[min(i, len(palette) - 1)], outline="")
            bars.append((bar, y, full))
            chart.create_text(bar_x + bar_max + 12, y, anchor="w",
                              text=f"{cash(v)}  ({v / total:.0%})", font=(FIG, 12), fill=TEXT)
        chart.configure(scrollregion=(0, 0, w, 80 + len(tot) * 34))
        if not animate:
            return
        t0 = time.perf_counter()

        def grow():  # each bar eases out over 0.5s, staggered 60ms after the one above
            elapsed, done = time.perf_counter() - t0, True
            for i, (bar, y, full) in enumerate(bars):
                p = min(max((elapsed - i * 0.06) / 0.5, 0), 1)
                done &= p == 1
                chart.coords(bar, bar_x, y - 10, bar_x + max(full * (1 - (1 - p) ** 3), 3), y + 10)
            chart_job["id"] = None if done else root.after(16, grow)

        grow()

    chart.bind("<Configure>", lambda e: draw_chart(counted_rows()))
    tabs.bind("<<NotebookTabChanged>>", lambda e: tabs.select() == str(chart) and draw_chart(
        counted_rows(), animate=True))

    # ---- money in vs money out, month by month ----
    LINE_IN, LINE_OUT = "#3DA866", "#B01030"  # picked to stay distinct for colour-blind readers
    SAVED, OVERSPENT = "#E3F3E9", "#F0BDC9"
    PLOT_L, PLOT_T, PLOT_B = 76, 84, 52
    trend_data = {"months": [], "slot": 1, "y": None}

    def draw_trend():
        trend.delete("all")
        w, h = max(trend.winfo_width(), 400), max(trend.winfo_height(), 300)
        mk = month_key()
        today = dt.date.today()
        rows = up_to(rows_with_balance(db, search=search_var.get()), today)
        this_month = today.isoformat()[:7]
        data = monthly_totals(rows, this_month) if mk == "All" else monthly_totals(rows, min(mk, this_month))[-12:]
        trend_data["months"] = data
        if not data:
            trend.create_text(w / 2, 80, text="No entries up to this month.", fill=MUTED, font=(FONT, 13))
            return
        trend.create_text(24, 26, anchor="w", text="Money in and out by month", font=(FIG, 14, "bold"), fill=TEXT)
        x = 24
        for color, label, thick in ((LINE_IN, "Money in", 3), (LINE_OUT, "Money out", 3),
                                    (SAVED, "Left over", 11), (OVERSPENT, "Overspent", 11)):
            trend.create_rectangle(x, 54 - thick / 2, x + 14, 54 + thick / 2, fill=color, outline="")
            t = trend.create_text(x + 20, 54, anchor="w", text=label, font=(FONT, 11), fill=MUTED)
            x = trend.bbox(t)[2] + 16

        top_v = max(max(i, o) for _, i, o in data) or Decimal(1)
        raw = top_v / 4
        mag = 10 ** (len(str(int(raw))) - 1)
        step = next(s * mag for s in (1, 2, Decimal("2.5"), 5, 10) if s * mag >= raw)
        ticks = [step * n for n in range(5) if step * (n - 1) < top_v]
        base, right = h - PLOT_B, w - 24
        scale = (base - PLOT_T) / float(ticks[-1])
        slot = trend_data["slot"] = (right - PLOT_L) / len(data)
        y_of = trend_data["y"] = lambda v: base - float(v) * scale
        pts = [(PLOT_L + slot * (n + 0.5), y_of(i), y_of(o)) for n, (_, i, o) in enumerate(data)]

        def shade(*corners, saved):
            trend.create_polygon(*corners, fill=SAVED if saved else OVERSPENT, outline="")

        for (xa, ia, oa), (xb, ib, ob) in zip(pts, pts[1:]):
            ga, gb = oa - ia, ob - ib  # gap between the lines; positive means money was left over
            if ga * gb < 0:  # the lines cross between these months: split the shading there
                f_ = ga / (ga - gb)
                xc, yc = xa + (xb - xa) * f_, ia + (ib - ia) * f_
                shade(xa, ia, xc, yc, xa, oa, saved=ga > 0)
                shade(xb, ib, xc, yc, xb, ob, saved=gb > 0)
            else:
                shade(xa, ia, xb, ib, xb, ob, xa, oa, saved=ga + gb > 0)

        for v in ticks:
            y = y_of(v)
            trend.create_line(PLOT_L, y, right, y, fill=RULE2 if v == 0 else RULE)
            trend.create_text(PLOT_L - 10, y, anchor="e", fill=MUTED, font=(FONT, 11),
                              text=cash(v).split(".")[0] if step % 1 == 0 else cash(v))

        for k, color in ((2, LINE_OUT), (1, LINE_IN)):
            if len(pts) > 1:
                trend.create_line(*[c for pt in pts for c in (pt[0], pt[k])], fill=color, width=2.5,
                                  joinstyle="round", capstyle="round", tags="line")
            if slot >= 24 or len(pts) == 1:  # dots would touch when there are many months
                for pt in pts:
                    trend.create_oval(pt[0] - 4, pt[k] - 4, pt[0] + 4, pt[k] + 4, fill=color, outline=SHEET,
                                      width=1.5, tags="line")
        if len(pts) == 1:
            trend.create_text((PLOT_L + right) / 2, base - 16, text="The lines start once you have two months of entries.",
                              fill=MUTED, font=(FONT, 11))
        every = -(-44 // slot)  # skip labels when months are closer than 44px
        for n, (m, _, _) in enumerate(data):
            if n % every == 0:
                year = m[:4] if n == 0 or m[5:] == "01" or every > 1 else ""
                trend.create_text(pts[n][0], base + 8, anchor="n", justify="center", fill=MUTED, font=(FONT, 11),
                                  text=f"{calendar.month_abbr[int(m[5:])]}\n{year}")

    def trend_tip(e):
        trend.delete("tip")
        data, slot = trend_data["months"], trend_data["slot"]
        n = int((e.x - PLOT_L) // slot)
        if not 0 <= n < len(data) or e.y < PLOT_T - 10:
            return
        m, inc, exp = data[n]
        mid = PLOT_L + slot * (n + 0.5)
        trend.create_line(mid, PLOT_T, mid, trend.winfo_height() - PLOT_B, fill=MUTED, dash=(3, 3), tags="tip")
        trend.tag_lower("tip", "line")
        for v, color in ((exp, LINE_OUT), (inc, LINE_IN)):
            y = trend_data["y"](v)
            trend.create_oval(mid - 6, y - 6, mid + 6, y + 6, fill=color, outline=SHEET, width=2, tags="tip")
        left = inc - exp
        t = trend.create_text(0, 0, anchor="nw", font=(FONT, 12), fill=TEXT, tags="tip", text=(
            f"{calendar.month_name[int(m[5:])]} {m[:4]}\nMoney in  {cash(inc)}\nMoney out  {cash(exp)}\n"
            + (f"Left over  {cash(left)}" if left >= 0 else f"Overspent by  {cash(-left)}")))
        x1, y1, x2, y2 = trend.bbox(t)
        x = mid + 24 if mid + 36 + x2 - x1 < trend.winfo_width() else mid - 24 - (x2 - x1)
        y = min(max(e.y - (y2 - y1) / 2, PLOT_T), trend.winfo_height() - PLOT_B - 14 - (y2 - y1))
        trend.move(t, x - x1, y - y1)
        trend.create_rectangle(x - 9, y - 7, x + x2 - x1 + 9, y + y2 - y1 + 7, fill=SHEET, outline=RULE2, tags="tip")
        trend.tag_raise(t)

    trend.bind("<Configure>", lambda e: draw_trend())
    trend.bind("<Motion>", trend_tip)
    trend.bind("<Leave>", lambda e: trend.delete("tip"))

    shown = {}  # card key -> (amount currently displayed, pending after id)

    def count_to(key, target, color):
        start, job = shown.get(key, (Decimal(0), None))
        if job:
            root.after_cancel(job)
        if private.get():
            card_vals[key].configure(text="•••••", foreground=MUTED)
            shown[key] = (Decimal(0), None)  # revealing counts up from zero
            return
        t0 = time.perf_counter()

        def step():
            p = min((time.perf_counter() - t0) / 0.45, 1)
            v = start + (target - start) * Decimal(1 - (1 - p) ** 3)
            card_vals[key].configure(text=cash(v), foreground=color)
            shown[key] = (v, root.after(16, step) if p < 1 else None)

        step()

    def refresh(*_):
        if post_due(db):
            flash("Added this month's repeating entries", GREEN)
        cur_box.configure(state="readonly" if is_empty(db) else "disabled")
        today_iso = dt.date.today().isoformat()
        mk = month_key()
        month_lbl.configure(text="All time" if mk == "All"
                            else f"{calendar.month_name[view['month']]} {view['year']}")
        used = [c for (c,) in db.execute("SELECT DISTINCT category FROM tx")]
        cat_box["values"] = CATEGORIES + sorted(set(used) - set(CATEGORIES))

        rtree.delete(*rtree.get_children())
        for r in get_repeats(db):
            sign = "+" if r[4] == "Income" else "−"
            rtree.insert("", "end", iid=str(r[0]), tags=(r[4],), values=(
                r[1], r[2], f"{CAT_ICONS.get(r[3], '📦')}  {r[3]}", f"{sign}{cash(r[5])}", r[6]))

        rows = rows_with_balance(db, mk, search_var.get())
        tree.delete(*tree.get_children())
        for i, r in enumerate(reversed(rows)):  # newest first
            sign = "+" if r[5] == "Income" else "−"
            tags = ("upcoming" if r[1] > today_iso else r[5],) + (("stripe",) if i % 2 else ())
            tree.insert("", "end", iid=str(r[0]), tags=tags,
                        values=(r[1], r[2], f"{CAT_ICONS.get(r[3], '📦')}  {r[3]}", f"{sign}{cash(r[6])}", cash(r[8]), r[4], r[7]))
        if rows:
            empty.place_forget()
        else:
            empty.place(relx=0.5, rely=0.4, anchor="center")

        counted = counted_rows()
        tot = category_totals(counted)
        inc = sum(v for (k, _), v in tot.items() if k == "Income")
        exp = sum(v for (k, _), v in tot.items() if k == "Expense")
        bal = balance_on(db, dt.date.today())
        for key, val, color in (("income", inc, GREEN), ("expense", exp, RED),
                                ("net", inc - exp, GREEN if inc >= exp else RED),
                                ("balance", bal, TEXT if bal >= 0 else RED)):
            count_to(key, val, color)
        draw_chart(counted, animate=True)
        draw_trend()

    search_var.trace_add("write", refresh)
    reset_form()
    apply_private()
    root.mainloop()
