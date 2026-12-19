#!/usr/bin/env python3
"""CoPOS Clone - clean-room, CoPOS-styled desktop simulator for testing.

A retro green-screen Tkinter front end over ``CoPOSSim`` (copos_sim_db.py)
with the classic menu paths mirrored from CoPOS:

  1) Register
  4.1) Item Database      4.2) Item Categories
  6.1) Inventory Count
  8.9) Pricing / Sale Files
  10.6.1) File Import     10.6.2) File Export

All logic lives in copos_sim_db.py; this module is a thin rendering layer.
Not affiliated with CoPOS - a test double implementing the published file
formats for exercising the copos-bridge translation layer.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import os
import sys
import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from copos_sim_db import CoPOSSim, parse_number, today_iso

# CoPOS terminal palette
BG = "#03150a"
PANEL = "#062210"
BAR = "#0b3d1e"
FG = "#4dff9a"
FG_DIM = "#2aa862"
FG_BRIGHT = "#b6ffd2"
AMBER = "#ffd166"
RED = "#ff6b6b"
BTN_BG = "#0f4a25"
BTN_ACTIVE = "#1c7a42"


def _pick_family(root, candidates):
    available = set(tkfont.families(root))
    for c in candidates:
        if c in available:
            return c
    return "TkFixedFont"


class SimApp(tk.Tk):
    def __init__(self, db_path=None, demo=False, today=None):
        super().__init__()
        self.db_path = db_path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "copos-sim.db")
        self.db = CoPOSSim(self.db_path)
        if demo or self.db.item_count() == 0:
            self.db.seed_dirty_demo(today=today)
        self.title("CoPOS Clone 6.6 — TEST DOUBLE")
        self.geometry("1080x720")
        self.minsize(940, 620)
        self.configure(bg=BG)
        self.mono = _pick_family(self, ["DejaVu Sans Mono", "Menlo", "Liberation Mono", "Courier New"])
        self._style_ttk()
        self.screen = "main_menu"
        self._cart: list[dict] = []
        self._sale_date = today
        self._last_receipt = ""
        self._last_export_path = None
        self._last_import_result = None
        self._build_shell()
        self.show_main_menu()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------ shell
    def _style_ttk(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Treeview", background="#021c0c", fieldbackground="#021c0c",
                        foreground=FG, bordercolor=BAR, font=(self.mono, 9), rowheight=23)
        style.map("Treeview", background=[("selected", BTN_ACTIVE)],
                  foreground=[("selected", "#ffffff")])
        style.configure("Treeview.Heading", background=BAR, foreground=FG,
                        font=(self.mono, 9, "bold"), relief="flat")
        style.map("Treeview.Heading", background=[("active", "#0f4a25")])
        style.configure("Vertical.TScrollbar", background=BTN_BG, troughcolor=BG,
                        arrowcolor=FG, bordercolor=BAR)
        style.configure("Horizontal.TScrollbar", background=BTN_BG, troughcolor=BG,
                        arrowcolor=FG, bordercolor=BAR)

    def _build_shell(self):
        head = tk.Frame(self, bg=PANEL, highlightthickness=1, highlightbackground=BAR)
        head.pack(fill="x")
        tk.Label(head, text="<<<< CoPOS Clone >>>>", bg=PANEL, fg=FG,
                 font=(self.mono, 15, "bold")).pack(side="left", padx=14, pady=8)
        tk.Label(head, text="TEST DOUBLE — clean-room simulator, not affiliated with CoPOS",
                 bg=PANEL, fg=FG_DIM, font=(self.mono, 9)).pack(side="left", padx=6)
        self.store_label = tk.Label(head, text=f"store: {os.path.basename(self.db_path)}  "
                                              f"build 6.6-05  items: {self.db.item_count()}",
                                    bg=PANEL, fg=FG_DIM, font=(self.mono, 9))
        self.store_label.pack(side="right", padx=14)

        self.content = tk.Frame(self, bg=BG)
        self.content.pack(fill="both", expand=True, padx=12, pady=10)

        self.status_var = tk.StringVar(value="Select an option.")
        status = tk.Frame(self, bg=PANEL, highlightthickness=1, highlightbackground=BAR)
        status.pack(fill="x")
        tk.Label(status, textvariable=self.status_var, bg=PANEL, fg=FG_BRIGHT, anchor="w",
                 font=(self.mono, 10), wraplength=1020, justify="left").pack(
            side="left", fill="x", expand=True, padx=12, pady=5)

        self.choice_bar = tk.Frame(self, bg=BAR)
        self.choice_bar.pack(fill="x", side="bottom")

    def _set_bar(self, buttons: list[tuple[str, callable]]):
        for w in self.choice_bar.winfo_children():
            w.destroy()
        for text, cmd in buttons:
            tk.Button(self.choice_bar, text=text, command=cmd, bg=BTN_BG, fg=FG,
                      activebackground=BTN_ACTIVE, activeforeground="#ffffff",
                      relief="flat", bd=0, font=(self.mono, 10), padx=12, pady=7,
                      cursor="hand2").pack(side="left", padx=(6, 0), pady=6)
        tk.Frame(self.choice_bar, bg=BAR).pack(side="left", fill="x", expand=True)

    def _clear(self):
        for w in self.content.winfo_children():
            w.destroy()

    def _title(self, text: str):
        tk.Label(self.content, text=text, bg=BG, fg=FG,
                 font=(self.mono, 13, "bold"), anchor="w").pack(fill="x", pady=(0, 8))

    def set_status(self, msg: str):
        self.status_var.set(msg)

    def refresh_store_label(self):
        self.store_label.configure(
            text=f"store: {os.path.basename(self.db_path)}  build 6.6-05  items: {self.db.item_count()}")

    def _on_close(self):
        try:
            self.db.close()
        finally:
            try:
                self.destroy()
            except tk.TclError:
                pass

    # ------------------------------------------------------------------ menu
    def show_main_menu(self):
        self.screen = "main_menu"
        self._clear()
        self._title("<<<< CoPOS - Main Menu >>>>")
        tk.Label(self.content,
                 text="  *1) Register         *4) Database          *6) Inventory/Item\n"
                      "  *8) Pricing/Margin     *10) Other/Controller\n\n"
                      "Choose an option from the simulated menu below.",
                 bg=BG, fg=FG_DIM, font=(self.mono, 11), justify="left", anchor="w").pack(fill="x", pady=(0, 14))
        grid = tk.Frame(self.content, bg=BG)
        grid.pack(fill="x")
        opts = [
            ("1) Register", self.show_register),
            ("4.1) Item Database", self.show_items),
            ("4.2) Item Categories", self.show_categories),
            ("6.1) Inventory Count", self.show_inventory),
            ("8.9) Pricing / Sale Files", self.show_pricing),
            ("10.6.1) File Import", self.show_import),
            ("10.6.2) File Export", self.show_export),
            ("0) Exit", self._on_close),
        ]
        for i, (text, cmd) in enumerate(opts):
            tk.Button(grid, text=text, command=cmd, bg=BTN_BG, fg=FG, anchor="w",
                      activebackground=BTN_ACTIVE, activeforeground="#ffffff", relief="flat",
                      bd=0, font=(self.mono, 11), padx=14, pady=10, cursor="hand2").grid(
                row=i // 2, column=i % 2, sticky="we", padx=5, pady=5)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)
        self._set_bar([("0) Exit", self._on_close)])
        self.set_status("CoPOS simulator ready. Demo data is dirty by design (duplicates, PLUs, bad categories).")
        self.refresh_store_label()

    # ------------------------------------------------------------------ 1 Register
    def show_register(self):
        self.screen = "register"
        self._clear()
        self._cart = []
        self._last_receipt = ""
        self._title("1) Register — ring a sale")
        body = tk.Frame(self.content, bg=BG)
        body.pack(fill="both", expand=True)

        left = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=BAR)
        left.pack(side="left", fill="y", padx=(0, 8))
        form = tk.Frame(left, bg=PANEL)
        form.pack(padx=12, pady=12)
        self.code_var = tk.StringVar()
        self.qty_var = tk.StringVar(value="1")
        self.member_var = tk.StringVar()
        self.cashier_var = tk.StringVar(value="BR")
        rows = [("Item code (scan / PLU / alt)", self.code_var),
                ("Quantity", self.qty_var),
                ("Member # (optional)", self.member_var),
                ("Cashier initials", self.cashier_var)]
        for i, (label, var) in enumerate(rows):
            tk.Label(form, text=label, bg=PANEL, fg=FG_DIM, font=(self.mono, 9)).grid(
                row=2 * i, column=0, sticky="w", pady=(6 if i else 0, 1))
            ent = tk.Entry(form, textvariable=var, bg="#021c0c", fg=FG, insertbackground=FG,
                           relief="flat", highlightthickness=1, highlightbackground=BAR,
                           highlightcolor=FG, font=(self.mono, 11), width=24)
            ent.grid(row=2 * i + 1, column=0, sticky="we")
            if var is self.code_var:
                self.code_entry = ent
                ent.bind("<Return>", lambda e: self.ring_item())
            if var is self.qty_var:
                self.qty_entry = ent
                ent.bind("<Return>", lambda e: self.ring_item())
        btns = tk.Frame(form, bg=PANEL)
        btns.grid(row=8, column=0, sticky="we", pady=(12, 0))
        tk.Button(btns, text="Ring item ⏎", command=self.ring_item, bg=BTN_BG, fg=FG,
                  activebackground=BTN_ACTIVE, activeforeground="#fff", relief="flat",
                  font=(self.mono, 10), padx=10, pady=6).pack(side="left")
        tk.Button(btns, text="Tender — Cash", command=lambda: self.tender_sale("cash"),
                  bg=BTN_BG, fg=AMBER, activebackground=BTN_ACTIVE, activeforeground="#fff",
                  relief="flat", font=(self.mono, 10), padx=10, pady=6).pack(side="left", padx=6)
        tk.Button(btns, text="Tender — Card", command=lambda: self.tender_sale("card"),
                  bg=BTN_BG, fg=FG, activebackground=BTN_ACTIVE, activeforeground="#fff",
                  relief="flat", font=(self.mono, 10), padx=10, pady=6).pack(side="left")
        tk.Button(btns, text="Clear sale", command=self.clear_sale, bg=PANEL, fg=FG_DIM,
                  activebackground=BTN_ACTIVE, activeforeground="#fff", relief="flat",
                  font=(self.mono, 10), padx=8, pady=6).pack(side="right")

        right = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=BAR)
        right.pack(side="left", fill="both", expand=True)
        tk.Label(right, text="SALE LINES", bg=PANEL, fg=FG_DIM, font=(self.mono, 9),
                 anchor="w").pack(fill="x", padx=10, pady=(10, 2))
        self.sale_list = tk.Listbox(right, bg="#021c0c", fg=FG, relief="flat",
                                    font=(self.mono, 10), selectbackground=BTN_ACTIVE,
                                    activestyle="none", height=11)
        self.sale_list.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        totals = tk.Frame(right, bg=PANEL)
        totals.pack(fill="x", padx=10, pady=(0, 4))
        self.gross_label = tk.Label(totals, text="Gross: $0.00", bg=PANEL, fg=FG, font=(self.mono, 10))
        self.discount_label = tk.Label(totals, text="Discounts: $0.00", bg=PANEL, fg=FG, font=(self.mono, 10))
        self.tax_label = tk.Label(totals, text="Tax: $0.00", bg=PANEL, fg=FG, font=(self.mono, 10))
        self.total_label = tk.Label(totals, text="TOTAL: $0.00", bg=PANEL, fg=AMBER,
                                    font=(self.mono, 13, "bold"))
        self.gross_label.grid(row=0, column=0, sticky="w", padx=(0, 14))
        self.discount_label.grid(row=0, column=1, sticky="w", padx=(0, 14))
        self.tax_label.grid(row=0, column=2, sticky="w", padx=(0, 14))
        self.total_label.grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self.receipt_label = tk.Label(right, text="", bg=PANEL, fg=FG_BRIGHT, font=(self.mono, 9),
                                      justify="left", anchor="w", wraplength=560)
        self.receipt_label.pack(fill="x", padx=10, pady=(2, 8))

        self._set_bar([("Main Menu", self.show_main_menu), ("Clear sale", self.clear_sale)])
        self.set_status("Register ready. Scan an item code and press Enter (or click Ring item).")
        self._update_totals()

    def _line_preview(self, item, qty: float, price_override=None):
        price, used_sale = self.db.active_sale_price(item, self._sale_date or today_iso())
        if price_override is not None:
            price, used_sale = price_override, False
        if price is None or price <= 0:
            raise ValueError(f"item {item['code']} has no sellable price")
        ext = round(price * qty, 2)
        return price, ext, used_sale

    def ring_item(self, code: str | None = None, qty: str | None = None):
        code = (code if code is not None else self.code_var.get()).strip()
        qty_s = (qty if qty is not None else self.qty_var.get()).strip() or "1"
        if not code:
            self.set_status("Scan or type an item code first.")
            return None
        qty = parse_number(qty_s)
        if qty is None or qty <= 0:
            self.set_status(f"Invalid quantity: {qty_s}")
            return None
        item = self.db.find_item(code)
        if item is None:
            self.set_status(f"*** UNKNOWN OR INACTIVE ITEM: {code} ***")
            return None
        try:
            price, ext, used_sale = self._line_preview(item, qty)
        except ValueError as exc:
            self.set_status(f"*** {exc} ***")
            return None
        self._cart.append({"code": item["code"], "qty": qty})
        self.sale_list.insert(
            "end",
            f"{item['code']:<15} {item['description'][:32]:<32} {qty:>5g} x {price:>6.2f} = {ext:>7.2f}"
            + ("  SALE" if used_sale else ""))
        self._update_totals()
        self.set_status(f"RANG: {item['description']}  ({item['code']})")
        self.code_var.set("")
        try:
            self.qty_var.set("1")
            self.code_entry.focus_set()
        except tk.TclError:
            pass
        return {"code": item["code"], "description": item["description"], "qty": qty,
                "price": price, "extension": ext}

    def clear_sale(self):
        self._cart = []
        if hasattr(self, "sale_list") and self.sale_list.winfo_exists():
            self.sale_list.delete(0, "end")
        self._update_totals()
        self.set_status("Sale cleared.")

    def _update_totals(self):
        if not hasattr(self, "gross_label") or not self.gross_label.winfo_exists():
            return
        if not self._cart:
            self.gross_label.configure(text="Gross: $0.00")
            self.discount_label.configure(text="Discounts: $0.00")
            self.tax_label.configure(text="Tax: $0.00")
            self.total_label.configure(text="TOTAL: $0.00")
            self.sale_list.delete(0, "end")
            return
        # Rebuild list from cart for consistent preview after quantity edits/removals
        self.sale_list.delete(0, "end")
        gross = disc = tax = total = 0.0
        member = self.member_var.get().strip()
        mrate = float(self.db.get_meta("member_discount_rate", "10.0") or 0) / 100.0
        trate = float(self.db.get_meta("tax_rate", "7.0") or 0) / 100.0
        for entry in self._cart:
            item = self.db.find_item(entry["code"])
            price, ext, used_sale = self._line_preview(item, entry["qty"])
            d = round(ext * mrate, 2) if (member and mrate > 0 and
                                         (item["discountable"] or "").upper() == "Y") else 0.0
            t = round((ext - d) * trate, 2) if (item["taxable"] or "").upper() == "Y" else 0.0
            gross += ext
            disc += d
            tax += t
            total += ext - d + t
            self.sale_list.insert(
                "end",
                f"{item['code']:<15} {item['description'][:32]:<32} {entry['qty']:>5g} x "
                f"{price:>6.2f} = {ext:>7.2f}" + ("  SALE" if used_sale else ""))
        self.gross_label.configure(text=f"Gross: ${gross:,.2f}")
        self.discount_label.configure(text=f"Discounts: ${disc:,.2f}")
        self.tax_label.configure(text=f"Tax: ${tax:,.2f}")
        self.total_label.configure(text=f"TOTAL: ${total:,.2f}")

    def tender_sale(self, tender: str = "cash"):
        if not self._cart:
            self.set_status("No items rung — scan an item before tendering.")
            return None
        try:
            res = self.db.register_sale(
                self._cart, cashier=self.cashier_var.get().strip() or "BR",
                member_no=self.member_var.get().strip(), tender=tender,
                sale_date=self._sale_date or None)
        except Exception as exc:  # noqa: BLE001 - shown in the terminal UI
            self.set_status(f"*** SALE FAILED: {exc} ***")
            return None
        receipt = (f"*** SALE #{res['sale_no']} COMPLETE ***  {res['sale_date']}  "
                   f"{res['cashier']}  {tender.upper()}  items={res['items_count']}  "
                   f"gross=${res['gross_sale']:.2f}  discount=${res['total_discount']:.2f}  "
                   f"tax=${res['sales_tax']:.2f}  TOTAL=${res['total_sale']:.2f}")
        self._last_receipt = receipt
        self._cart = []
        self.sale_list.delete(0, "end")
        self._update_totals()
        if hasattr(self, "receipt_label") and self.receipt_label.winfo_exists():
            self.receipt_label.configure(text=receipt)
        self.set_status(receipt)
        self.refresh_store_label()
        return res

    # ------------------------------------------------------------------ 4.1 items
    def show_items(self):
        self.screen = "items"
        self._clear()
        self._title("4.1) Item Database (with Query)")
        top = tk.Frame(self.content, bg=BG)
        top.pack(fill="x", pady=(0, 6))
        tk.Label(top, text="Find:", bg=BG, fg=FG_DIM, font=(self.mono, 10)).pack(side="left")
        self.search_var = tk.StringVar()
        entry = tk.Entry(top, textvariable=self.search_var, bg="#021c0c", fg=FG,
                         insertbackground=FG, relief="flat", font=(self.mono, 10), width=32)
        entry.pack(side="left", padx=6)
        entry.bind("<Return>", lambda e: self.refresh_items())
        tk.Button(top, text="Search (F6)", command=self.refresh_items, bg=BTN_BG, fg=FG,
                  activebackground=BTN_ACTIVE, relief="flat", font=(self.mono, 10),
                  padx=8, pady=3).pack(side="left")
        self.items_count_label = tk.Label(top, text="", bg=BG, fg=FG_DIM, font=(self.mono, 10))
        self.items_count_label.pack(side="right")

        wrap = tk.Frame(self.content, bg=PANEL, highlightthickness=1, highlightbackground=BAR)
        wrap.pack(fill="both", expand=True)
        cols = ("code", "description", "dept", "category", "brand", "cost", "srp", "qoh", "active", "item_int")
        self.items_tree = self._make_tree(wrap, cols, [
            ("code", "Item Code", 120), ("description", "Description", 260), ("dept", "Dept", 50),
            ("category", "Category", 80), ("brand", "Brand", 70), ("cost", "Cost", 70),
            ("srp", "SRP", 70), ("qoh", "QOH", 60), ("active", "Active", 55), ("item_int", "Int#", 60),
        ])
        self._set_bar([("Main Menu", self.show_main_menu), ("Refresh (F6)", self.refresh_items)])
        self.set_status("4.1 Item Database: view/search the simulated CoPOS item file.")
        self.refresh_items()

    def _make_tree(self, parent, cols, spec):
        tree = ttk.Treeview(parent, columns=cols, show="headings")
        for col, label, width in spec:
            tree.heading(col, text=label)
            tree.column(col, width=width, anchor="w", stretch=(col == "description"))
        y = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        x = ttk.Scrollbar(parent, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=y.set, xscrollcommand=x.set)
        y.pack(side="right", fill="y")
        x.pack(side="bottom", fill="x")
        tree.pack(side="left", fill="both", expand=True)
        tree.tag_configure("inactive", foreground=FG_DIM)
        tree.tag_configure("negative", foreground=RED)
        return tree

    def refresh_items(self, search: str | None = None):
        if search is not None:
            self.search_var.set(search)
        rows = self.db.list_items(self.search_var.get() if hasattr(self, "search_var") else "")
        if not hasattr(self, "items_tree") or not self.items_tree.winfo_exists():
            return rows
        self.items_tree.delete(*self.items_tree.get_children())
        for r in rows:
            tags = []
            if (r["active"] or "Y") == "N":
                tags.append("inactive")
            if (r["qty_on_hand"] or 0) < 0:
                tags.append("negative")
            self.items_tree.insert("", "end", tags=tags, values=(
                r["code"], r["description"], r["department"], r["category_code"],
                r["brand_code"], _money(r["unit_cost"]), _money(r["unit_srp"]),
                _num(r["qty_on_hand"]), r["active"], r["item_int"] or ""))
        self.items_count_label.configure(text=f"{len(rows)} item(s) shown / {self.db.item_count()} total")
        return rows

    # ------------------------------------------------------------------ 4.2 categories
    def show_categories(self):
        self.screen = "categories"
        self._clear()
        self._title("4.2) Item Category Database")
        wrap = tk.Frame(self.content, bg=PANEL, highlightthickness=1, highlightbackground=BAR)
        wrap.pack(fill="both", expand=True)
        cols = ("code", "description", "food", "rw", "margin", "int")
        self.cats_tree = self._make_tree(wrap, cols, [
            ("code", "Category Code", 120), ("description", "Description", 320),
            ("food", "Food", 60), ("rw", "Random Wt", 90), ("margin", "Margin", 80),
            ("int", "Int#", 60),
        ])
        self.refresh_categories()
        self._set_bar([("Main Menu", self.show_main_menu), ("Refresh", self.refresh_categories)])
        self.set_status("4.2 Item Category Database (ITMCAT.TXT imports overwrite matching codes).")

    def refresh_categories(self):
        rows = self.db.list_categories()
        if hasattr(self, "cats_tree") and self.cats_tree.winfo_exists():
            self.cats_tree.delete(*self.cats_tree.get_children())
            for r in rows:
                self.cats_tree.insert("", "end", values=(
                    r["code"], r["description"], r["food_item"], r["random_weight"],
                    _num(r["margin"]), r["category_int"]))
        return rows

    # ------------------------------------------------------------------ 6.1 inventory
    def show_inventory(self):
        self.screen = "inventory"
        self._clear()
        self._title("6.1) Inventory Count")
        cs = self.db.counts_summary()
        tk.Label(self.content,
                 text=f"Items on hand: {self.db.item_count()}    Count snapshot rows: {cs['rows']} "
                      f"(units {cs['units']:g})\n"
                      "CoPOS 6.1.3 exports INYYYYMM.TXT (tab-delimited). The simulator writes the "
                      "current quantity-on-hand for every item.",
                 bg=BG, fg=FG_DIM, font=(self.mono, 10), justify="left", anchor="w").pack(
            fill="x", pady=(0, 8))
        wrap = tk.Frame(self.content, bg=PANEL, highlightthickness=1, highlightbackground=BAR)
        wrap.pack(fill="both", expand=True)
        cols = ("code", "description", "qty", "reorder", "location", "dept", "category")
        self.inv_tree = self._make_tree(wrap, cols, [
            ("code", "Item Code", 130), ("description", "Description", 300),
            ("qty", "QOH", 70), ("reorder", "Re-Order", 80), ("location", "Location", 100),
            ("dept", "Dept", 55), ("category", "Category", 90),
        ])
        self.refresh_inventory()
        btns = tk.Frame(self.content, bg=BG)
        btns.pack(fill="x", pady=(8, 0))
        tk.Button(btns, text="6.1.3 Export Count File (INYYYYMM.TXT)…",
                  command=self._export_counts_clicked, bg=BTN_BG, fg=FG,
                  activebackground=BTN_ACTIVE, relief="flat", font=(self.mono, 10),
                  padx=10, pady=5).pack(side="left")
        self._set_bar([("Main Menu", self.show_main_menu), ("Refresh", self.refresh_inventory)])
        self.set_status("6.1 Inventory Count. Zero/negative quantities are flagged red.")

    def refresh_inventory(self):
        rows = self.db.list_items()
        if hasattr(self, "inv_tree") and self.inv_tree.winfo_exists():
            self.inv_tree.delete(*self.inv_tree.get_children())
            for r in rows:
                tags = []
                if (r["qty_on_hand"] or 0) <= 0:
                    tags.append("negative")
                self.inv_tree.insert("", "end", tags=tags, values=(
                    r["code"], r["description"], _num(r["qty_on_hand"]),
                    _num(r["reorder_level"]), r["location"], r["department"], r["category_code"]))
        return rows

    # ------------------------------------------------------------------ 8.9 pricing
    def show_pricing(self):
        self.screen = "pricing"
        self._clear()
        self._title("8.9) Pricing / Margin")
        tk.Label(self.content,
                 text="8.9.8  Process CoPOS Sales Files      (SA######.TXT)\n"
                      "8.9.9  Process Price Change Files     (IPTMP###.TXT)\n\n"
                      "Both file types update matching items in the simulator database.",
                 bg=BG, fg=FG_DIM, font=(self.mono, 11), justify="left", anchor="w").pack(
            fill="x", pady=(0, 12))
        row = tk.Frame(self.content, bg=BG)
        row.pack(fill="x")
        tk.Button(row, text="8.9.9 Import Price File (IPTMP###.TXT)…",
                  command=lambda: self._import_clicked("pricing"), bg=BTN_BG, fg=FG,
                  activebackground=BTN_ACTIVE, relief="flat", font=(self.mono, 10),
                  padx=10, pady=7).pack(side="left")
        tk.Button(row, text="8.9.8 Import Sale File (SA######.TXT)…",
                  command=lambda: self._import_clicked("sale_file"), bg=BTN_BG, fg=FG,
                  activebackground=BTN_ACTIVE, relief="flat", font=(self.mono, 10),
                  padx=10, pady=7).pack(side="left", padx=8)
        self.pricing_log = tk.Text(self.content, height=10, bg=PANEL, fg=FG_BRIGHT,
                                   relief="flat", font=(self.mono, 9), state="disabled",
                                   wrap="word", padx=8, pady=8)
        self.pricing_log.pack(fill="both", expand=True, pady=(10, 0))
        self._set_bar([("Main Menu", self.show_main_menu)])
        self.set_status("8.9 Pricing / Sale files ready.")

    # ------------------------------------------------------------------ 10.6.1 import
    def show_import(self):
        self.screen = "import"
        self._clear()
        self._title("10.6.1) File Import")
        tk.Label(self.content,
                 text="Import CoPOS Generic Exports / templates.  Your file is auto-detected; "
                      "existing item codes are updated, blank cells leave existing values alone.",
                 bg=BG, fg=FG_DIM, font=(self.mono, 10), justify="left", anchor="w", wraplength=980).pack(
            fill="x", pady=(0, 10))
        row = tk.Frame(self.content, bg=BG)
        row.pack(fill="x")
        choices = [
            ("Item Categories (ITMCAT.TXT)…", "categories"),
            ("Items (ITEMS###.TXT)…", "items"),
            ("Inventory Count (INYYYYMM.TXT)…", "counts"),
            ("In-Store Location File…", "location"),
            ("Auto-detect any file…", None),
        ]
        for text, kind in choices:
            tk.Button(row, text=text, command=lambda k=kind: self._import_clicked(k),
                      bg=BTN_BG, fg=FG, activebackground=BTN_ACTIVE, relief="flat",
                      font=(self.mono, 10), padx=10, pady=7).pack(side="left", padx=(0, 6))
        self.import_log = tk.Text(self.content, height=12, bg=PANEL, fg=FG_BRIGHT,
                                  relief="flat", font=(self.mono, 9), state="disabled",
                                  wrap="word", padx=8, pady=8)
        self.import_log.pack(fill="both", expand=True, pady=(10, 0))
        self._set_bar([("Main Menu", self.show_main_menu)])
        self.set_status("10.6.1 File Import ready.")

    def _log_to(self, widget, text: str):
        if widget is None or not widget.winfo_exists():
            return
        widget.configure(state="normal")
        widget.insert("end", text.rstrip() + "\n")
        widget.see("end")
        widget.configure(state="disabled")

    def _import_clicked(self, kind: str | None):
        initial = {"categories": "ITMCAT.TXT", "items": "ITEMS001.TXT",
                   "counts": f"IN{_dt.date.today().strftime('%Y%m')}.TXT",
                   "pricing": "IPTMP001.TXT", "sale_file": "SA000001.TXT"}.get(kind or "", "")
        path = filedialog.askopenfilename(title="Choose a CoPOS file to import",
                                          filetypes=[("CoPOS text files", "*.TXT *.txt *.tsv"),
                                                     ("All files", "*")],
                                          initialfile=initial or None)
        if not path:
            return None
        try:
            res = self.do_import_file(path, kind=kind)
        except Exception as exc:  # noqa: BLE001 - shown in the terminal UI
            self.set_status(f"*** IMPORT FAILED: {exc} ***")
            return None
        return res

    def do_import_file(self, path: str, kind: str | None = None):
        """Import one file by detected or forced kind (no dialogs; testable)."""
        res = self.db.import_file(path)
        if res.get("error"):
            msg = f"*** {res['error']} ***"
            self.set_status(msg)
            for wname in ("import_log", "pricing_log"):
                w = getattr(self, wname, None)
                if w is not None:
                    self._log_to(w, msg)
            return res
        detail = ", ".join(f"{k}={v}" for k, v in res.items()
                           if k not in ("kind", "errors") and not isinstance(v, (list, dict)))
        lines = [f"=== IMPORTED {os.path.basename(path)} as {res.get('kind')}: {detail}"]
        for err in res.get("errors", []):
            lines.append(f"  note: {err}")
        if res.get("unknown"):
            lines.append(f"  unknown codes: {', '.join(str(x) for x in res['unknown'][:10])}")
        text = "\n".join(lines)
        self._last_import_result = res
        self.set_status(f"{res.get('kind', 'file')} import: {detail}")
        for wname in ("import_log", "pricing_log"):
            w = getattr(self, wname, None)
            if w is not None:
                self._log_to(w, text)
        self.refresh_store_label()
        return res

    # ------------------------------------------------------------------ 10.6.2 export
    def show_export(self):
        self.screen = "export"
        self._clear()
        self._title("10.6.2) File Export")
        tk.Label(self.content,
                 text="Write CoPOS-compatible files (generic exports are importable by CoPOS).",
                 bg=BG, fg=FG_DIM, font=(self.mono, 10), anchor="w").pack(fill="x", pady=(0, 10))
        grid = tk.Frame(self.content, bg=BG)
        grid.pack(fill="x")
        opts = [
            ("6.8 Item Export (ITEMS001.TXT)…", "items"),
            ("4.2 Item Categories (ITMCAT.TXT)…", "categories"),
            ("8.1 Pricing File (IPTMP001.TXT)…", "pricing"),
            ("6.21 Item Movement Report…", "movement"),
            ("6.1.3 Inventory Count (INYYYYMM.TXT)…", "counts"),
            ("Transaction Log (txMMDDYY.TXT)…", "tlog"),
        ]
        for i, (text, kind) in enumerate(opts):
            tk.Button(grid, text=text, command=lambda k=kind: self._export_clicked(k),
                      bg=BTN_BG, fg=FG, activebackground=BTN_ACTIVE, relief="flat",
                      anchor="w", font=(self.mono, 10), padx=10, pady=8).grid(
                row=i // 2, column=i % 2, sticky="we", padx=4, pady=4)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)
        self.export_log = tk.Text(self.content, height=12, bg=PANEL, fg=FG_BRIGHT,
                                  relief="flat", font=(self.mono, 9), state="disabled",
                                  wrap="word", padx=8, pady=8)
        self.export_log.pack(fill="both", expand=True, pady=(10, 0))
        self._set_bar([("Main Menu", self.show_main_menu)])
        self.set_status("10.6.2 File Export ready. All files are tab-delimited with headers.")

    def default_export_name(self, kind: str, month: str | None = None, date: str | None = None) -> str:
        if kind == "items":
            return "ITEMS001.TXT"
        if kind == "categories":
            return "ITMCAT.TXT"
        if kind == "pricing":
            return "IPTMP001.TXT"
        if kind == "movement":
            return "MOVEMENT.TXT"
        if kind == "counts":
            m = (month or today_iso()[:7]).replace("-", "")
            return f"IN{m}.TXT"
        if kind == "tlog":
            d = date or self.db.latest_sale_date()
            yy, mm, dd = d.split("-")
            return f"tx{mm}{dd}{yy[2:4]}.txt"
        return "EXPORT.TXT"

    def export_text(self, kind: str, month: str | None = None, date: str | None = None) -> str:
        if kind == "items":
            return self.db.export_items_text()
        if kind == "categories":
            return self.db.export_categories_text()
        if kind == "pricing":
            return self.db.export_pricing_text()
        if kind == "movement":
            return self.db.export_movement_text()
        if kind == "counts":
            return self.db.export_counts_text(month)
        if kind == "tlog":
            return self.db.export_tlog_text(date)
        raise ValueError(f"unknown export kind: {kind}")

    def do_export(self, kind: str, path: str | None = None, month: str | None = None,
                  date: str | None = None) -> dict:
        """Write one export file and return info (no dialogs; testable)."""
        if path is None:
            path = os.path.join(os.path.dirname(os.path.abspath(self.db_path)),
                                self.default_export_name(kind, month, date))
        text = self.export_text(kind, month=month, date=date)
        os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        self._last_export_path = path
        msg = f"=== EXPORTED {kind}: {path} ({len(text)} chars)"
        self.set_status(msg)
        w = getattr(self, "export_log", None)
        if w is not None:
            self._log_to(w, msg)
        return {"kind": kind, "path": os.path.abspath(path), "chars": len(text)}

    def _export_clicked(self, kind: str):
        initial = self.default_export_name(kind)
        path = filedialog.asksaveasfilename(title="Save CoPOS export", initialfile=initial,
                                            defaultextension=".TXT",
                                            filetypes=[("CoPOS text files", "*.TXT *.txt"),
                                                       ("All files", "*")])
        if not path:
            return None
        try:
            res = self.do_export(kind, path)
        except Exception as exc:  # noqa: BLE001 - shown in the terminal UI
            self.set_status(f"*** EXPORT FAILED: {exc} ***")
            return None
        return res

    def _export_counts_clicked(self):
        res = self._export_clicked("counts")
        if res is not None:
            self.show_inventory()

    # ------------------------------------------------------------------ misc
    def seed_demo(self, today: str | None = None):
        seed = self.db.seed_dirty_demo(today=today)
        self.refresh_store_label()
        self.set_status(f"Seeded dirty demo data: {seed.get('items')} items, "
                        f"{seed.get('categories')} categories")
        if self.screen == "main_menu":
            self.show_main_menu()
        return seed

    def counts_text(self, month: str | None = None) -> str:
        return self.db.export_counts_text(month)


def _money(v) -> str:
    if v is None or v == "":
        return ""
    try:
        return f"{float(v):.2f}"
    except (TypeError, ValueError):
        return str(v)


def _num(v) -> str:
    if v is None or v == "":
        return ""
    try:
        return f"{float(v):g}"
    except (TypeError, ValueError):
        return str(v)


def main(argv=None):
    p = argparse.ArgumentParser(description="CoPOS Clone desktop simulator (clean-room test double)")
    p.add_argument("--db", help="SQLite database file (default ./copos-sim.db)")
    p.add_argument("--demo", action="store_true", help="(re)seed dirty demo data on start")
    p.add_argument("--today", help="override demo date YYYY-MM-DD")
    args = p.parse_args(argv)
    app = SimApp(db_path=args.db, demo=args.demo, today=args.today)
    app.mainloop()


if __name__ == "__main__":
    main()
