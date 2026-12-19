#!/usr/bin/env python3
"""copos-sim CLI - headless control of the clean-room CoPOS simulator.

Examples
--------
    python3 copos_sim_cli.py --db /tmp/copos.db init --demo
    python3 copos_sim_cli.py --db /tmp/copos.db list-items --search chips
    python3 copos_sim_cli.py --db /tmp/copos.db import /path/to/ITEMS001.TXT
    python3 copos_sim_cli.py --db /tmp/copos.db export items /tmp/out/ITEMS001.TXT
    python3 copos_sim_cli.py --db /tmp/copos.db sale 012000161155:1 400123460001:2
    python3 copos_sim_cli.py --db /tmp/copos.db export tlog /tmp/out/tx122626.txt
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import copos_codec as codec
from copos_sim_db import CoPOSSim, today_iso


def _db(args) -> CoPOSSim:
    path = args.db or os.path.join(os.path.dirname(os.path.abspath(__file__)), "copos-sim.db")
    return CoPOSSim(path)


def _write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def cmd_init(args) -> int:
    sim = _db(args)
    try:
        if args.demo:
            seed = sim.seed_dirty_demo(today=args.today or None)
            print(f"Seeded dirty demo data in {sim.path}: {seed.get('items')} items, "
                  f"{seed.get('categories')} categories, {seed.get('locations')} locations, "
                  f"{len(seed.get('sales', []))} sales, {len(seed.get('returns', []))} returns")
            if seed.get("sale_error"):
                print(f"  sale seed error: {seed['sale_error']}")
        else:
            print(f"Initialised empty CoPOS simulator at {sim.path} ({sim.item_count()} items)")
    finally:
        sim.close()
    return 0


def cmd_reset(args) -> int:
    sim = _db(args)
    try:
        sim.reset()
        print(f"Cleared all data in {sim.path}")
    finally:
        sim.close()
    return 0


def cmd_import(args) -> int:
    sim = _db(args)
    try:
        rc = 0
        for path in args.files:
            res = sim.import_file(path)
            kind = res.get("kind", "?")
            if res.get("error"):
                print(f"{os.path.basename(path)}: ERROR {res['error']}")
                rc = 1
                continue
            detail = ", ".join(f"{k}={v}" for k, v in res.items()
                               if k not in ("kind", "errors") and not isinstance(v, (list, dict)))
            print(f"{os.path.basename(path)}: {kind} imported ({detail})")
            for err in res.get("errors", [])[:10]:
                print(f"  note: {err}")
            if res.get("unknown"):
                print(f"  unknown codes: {', '.join(str(x) for x in res['unknown'][:10])}")
            if args.json:
                print(json.dumps(res, indent=2, default=str))
        return rc
    finally:
        sim.close()


def cmd_export(args) -> int:
    sim = _db(args)
    try:
        kind = args.kind
        if kind == "items":
            out = args.out or "ITEMS001.TXT"
            _write(out, sim.export_items_text())
        elif kind == "categories":
            out = args.out or "ITMCAT.TXT"
            _write(out, sim.export_categories_text())
        elif kind == "pricing":
            out = args.out or "IPTMP001.TXT"
            _write(out, sim.export_pricing_text())
        elif kind == "movement":
            out = args.out or "MOVEMENT.TXT"
            _write(out, sim.export_movement_text())
        elif kind == "counts":
            month = args.month or today_iso()[:7]
            out = args.out or f"IN{month.replace('-', '')}.TXT"
            _write(out, sim.export_counts_text(month))
        elif kind == "tlog":
            date = args.date or sim.latest_sale_date()
            out = args.out or f"tx{date[5:7]}{date[8:10]}{date[2:4]}.txt"
            _write(out, sim.export_tlog_text(date))
        else:
            print(f"unknown export kind: {kind}")
            return 1
        print(f"Wrote {kind} to {out} ({os.path.getsize(out)} bytes)")
        if args.json:
            print(json.dumps({"kind": kind, "out": os.path.abspath(out)}, indent=2))
        return 0
    finally:
        sim.close()


def cmd_list_items(args) -> int:
    sim = _db(args)
    try:
        rows = sim.list_items(args.search or "")
        print(f"{len(rows)} item(s):")
        for r in rows:
            print(f"  {r['code']:<16} {r['description'][:34]:<34} cat={r['category_code'] or '-':<6} "
                  f"dept={r['department'] or '-':<3} srp={r['unit_srp'] if r['unit_srp'] is not None else '':<7} "
                  f"qoh={r['qty_on_hand'] if r['qty_on_hand'] is not None else 0:<5g} "
                  f"active={r['active']} int={r['item_int']}")
    finally:
        sim.close()
    return 0


def cmd_show_item(args) -> int:
    sim = _db(args)
    try:
        row = sim.find_item(args.code, include_inactive=True)
        if row is None:
            print(f"No item found for code {args.code}")
            return 1
        for k in row.keys():
            v = row[k]
            if v not in (None, ""):
                print(f"{k:<22} {v}")
    finally:
        sim.close()
    return 0


def cmd_categories(args) -> int:
    sim = _db(args)
    try:
        rows = sim.list_categories()
        print(f"{len(rows)} categor{'y' if len(rows) == 1 else 'ies'}:")
        for r in rows:
            print(f"  {r['code']:<10} int={r['category_int']:<3} food={r['food_item']} rw={r['random_weight']} "
                  f"margin={r['margin']} {r['description']}")
    finally:
        sim.close()
    return 0


def _parse_sale_lines(items: list[str]) -> list[dict]:
    out = []
    for spec in items:
        if ":" in spec:
            code, qty = spec.rsplit(":", 1)
            out.append({"code": code, "qty": float(qty)})
        else:
            out.append({"code": spec, "qty": 1})
    return out


def cmd_sale(args) -> int:
    sim = _db(args)
    try:
        res = sim.register_sale(
            _parse_sale_lines(args.items), cashier=args.cashier or "BR",
            member_no=args.member or "", tender=args.tender or "cash",
            register_no=args.register or "1", sale_date=args.date or None)
        print(f"Sale #{res['sale_no']} on {res['sale_date']}: "
              f"gross={res['gross_sale']:.2f} discount={res['total_discount']:.2f} "
              f"tax={res['sales_tax']:.2f} total={res['total_sale']:.2f} "
              f"net={res['net_sale']:.2f} items={res['items_count']}")
        for l in res["lines"]:
            print(f"  {l['item_code']:<16} {l['description'][:34]:<34} qty={l['qty']:g} "
                  f"price={l['price']:.2f} ext={l['extension']:.2f}")
    finally:
        sim.close()
    return 0


def cmd_return(args) -> int:
    sim = _db(args)
    try:
        res = sim.register_return(
            _parse_sale_lines(args.items), cashier=args.cashier or "BR",
            register_no=args.register or "1", return_date=args.date or None,
            method=args.method or 1)
        print(f"Return #{res['return_no']} on {res['return_date']}: "
              f"gross={res['gross_return']:.2f} tax={res['sales_tax']:.2f} "
              f"net={res['net_return']:.2f} items={res['items_count']}")
        for l in res["lines"]:
            print(f"  {l['item_code']:<16} {l['description'][:34]:<34} qty={l['qty']:g} "
                  f"price={l['price']:.2f} ext={l['extension']:.2f}")
    finally:
        sim.close()
    return 0


def cmd_summary(args) -> int:
    sim = _db(args)
    try:
        s = sim.sales_summary(args.date or None)
        print(f"Items: {sim.item_count()}  Categories: {sim.category_count()}  "
              f"Sales: {s['sales_count']}  Returns: {s['return_count']}  "
              f"Net total: {s['sales_total'] - s['returns_total']:.2f}  Tax: {s['sales_tax']:.2f}")
    finally:
        sim.close()
    return 0


def cmd_detect(args) -> int:
    for path in args.files:
        print(f"{os.path.basename(path)}\t{codec.detect_kind(path)}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="copos-sim", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--db", help="SQLite database file (default ./copos-sim.db)")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp):
        sp.add_argument("--json", action="store_true")

    sp = sub.add_parser("init", help="create/initialise the database; --demo seeds dirty test data")
    common(sp)
    sp.add_argument("--demo", action="store_true")
    sp.add_argument("--today", help="override demo date YYYY-MM-DD")
    sp.set_defaults(func=cmd_init)

    sp = sub.add_parser("reset", help="clear all simulator data")
    common(sp)
    sp.set_defaults(func=cmd_reset)

    sp = sub.add_parser("import", help="import CoPOS files by detected kind")
    common(sp)
    sp.add_argument("files", nargs="+")
    sp.set_defaults(func=cmd_import)

    sp = sub.add_parser("export", help="export CoPOS-format files")
    common(sp)
    sp.add_argument("kind", choices=["items", "categories", "pricing", "movement", "counts", "tlog"])
    sp.add_argument("out", nargs="?")
    sp.add_argument("--month", help="count month YYYY-MM")
    sp.add_argument("--date", help="transaction-log date YYYY-MM-DD")
    sp.set_defaults(func=cmd_export)

    sp = sub.add_parser("list-items", help="list/search items")
    common(sp)
    sp.add_argument("--search", default="")
    sp.set_defaults(func=cmd_list_items)

    sp = sub.add_parser("show-item", help="show every field of one item")
    common(sp)
    sp.add_argument("code")
    sp.set_defaults(func=cmd_show_item)

    sp = sub.add_parser("categories", help="list categories")
    common(sp)
    sp.set_defaults(func=cmd_categories)

    sp = sub.add_parser("sale", help="ring a sale: CODE[:QTY] ...")
    common(sp)
    sp.add_argument("items", nargs="+")
    sp.add_argument("--cashier", default="BR")
    sp.add_argument("--member", default="")
    sp.add_argument("--tender", default="cash")
    sp.add_argument("--register", default="1")
    sp.add_argument("--date")
    sp.set_defaults(func=cmd_sale)

    sp = sub.add_parser("return", help="ring a return: CODE[:QTY] ...")
    common(sp)
    sp.add_argument("items", nargs="+")
    sp.add_argument("--cashier", default="BR")
    sp.add_argument("--register", default="1")
    sp.add_argument("--date")
    sp.add_argument("--method", type=int, default=1)
    sp.set_defaults(func=cmd_return)

    sp = sub.add_parser("summary", help="sales/item counts overview")
    common(sp)
    sp.add_argument("--date")
    sp.set_defaults(func=cmd_summary)

    sp = sub.add_parser("detect", help="detect the CoPOS kind of files")
    common(sp)
    sp.add_argument("files", nargs="+")
    sp.set_defaults(func=cmd_detect)

    args = p.parse_args(argv)
    return args.func(args) or 0


if __name__ == "__main__":
    raise SystemExit(main())
