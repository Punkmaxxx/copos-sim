"""Offline unit + GUI tests for the clean-room CoPOS simulator.

Run from copos-sim/:  python3 -m unittest test_copos_sim -v
GUI tests need a display; run under xvfb-run on headless boxes.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import copos_codec as codec
import copos_sim_cli as cli
from copos_sim_db import (
    CoPOSSim, ITEM_DB_KEYS, canonical_code, gtin_check_digit, make_gtin,
    parse_date_iso, parse_number, us_date, yn,
)


def _item_row(**over):
    row = {k: "" for k in codec.ITEM_KEYS}
    row.update({"code": make_gtin("012345678"), "description": "Test Item",
                "department": "1", "category_code": "GROC", "unit_cost": "2.00",
                "margin": "33", "unit_srp": "2.99", "item_units": "EA", "food_item": "Y",
                "random_weight": "N", "ebt_eligible": "Y", "discountable": "Y",
                "taxable": "N", "shelf_tags": "Y", "qty_on_hand": "5", "active": "Y",
                "date_added": "12/15/2026"})
    row.update(over)
    return row


class TempDBTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="copos-sim-test-")
        self.db_path = os.path.join(self.tmp, "copos.db")
        self.sim = CoPOSSim(self.db_path)

    def tearDown(self):
        try:
            self.sim.close()
        finally:
            shutil.rmtree(self.tmp, ignore_errors=True)


class CodecTests(unittest.TestCase):
    def test_item_columns_and_roundtrip(self):
        self.assertEqual(len(codec.ITEM_COLUMNS), 74)
        self.assertEqual(codec.ITEM_COLUMNS[0], ("code", "UPC/PLU"))
        self.assertEqual(codec.ITEM_COLUMNS[-1][0], "allergen_string")
        row = _item_row()
        for i in range(1, 8):
            row[f"keyword{i}"] = f"kw{i}"
        row["description"] = "Tab\tinside\nnewline"
        text = codec.write_table_text(codec.ITEM_COLUMNS, [row], preamble=codec.item_preamble())
        lines = text.splitlines()
        self.assertEqual(len(lines), 3 + 1 + 1)  # preamble + header + data
        self.assertIn("UPC/PLU", lines[3])
        parsed = codec.parse_table_text(text, codec.ITEM_COLUMNS)
        self.assertEqual(len(parsed), 1)
        p = parsed[0]
        self.assertEqual(p["code"], row["code"])
        self.assertEqual(p["description"], "Tab inside newline")  # tabs/newlines sanitised
        # all seven keyword columns stay distinct through the duplicate header
        self.assertEqual([p[f"keyword{i}"] for i in range(1, 8)], [f"kw{i}" for i in range(1, 8)])

    def test_headerless_positional_fallback(self):
        row = _item_row(code="012000161001", description="Positional Row")
        keys = [k for k, _ in codec.ITEM_COLUMNS]
        line = "\t".join(str(row[k]) for k in keys)
        parsed = codec.parse_table_text(line + "\n", codec.ITEM_COLUMNS)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["code"], "012000161001")
        self.assertEqual(parsed[0]["description"], "Positional Row")
        self.assertEqual(parsed[0]["keyword1"], "")

    def test_other_table_roundtrips(self):
        cat = {"code": "CHIP", "description": "Chips & Snacks", "food_item": "Y",
               "random_weight": "N", "margin": "33"}
        parsed = codec.parse_category_text(codec.write_table_text(
            codec.CATEGORY_COLUMNS, [cat], preamble=codec.category_preamble()))
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["code"], "CHIP")
        self.assertEqual(parsed[0]["margin"], 33.0)

        price = {"code": "012000161001", "description": "Cola", "unit_cost": "4.50",
                 "unit_srp": "7.99", "qty_case": "12", "case_cost": "$54.00", "case_retail": ""}
        parsed = codec.parse_pricing_text(codec.write_table_text(
            codec.PRICING_COLUMNS, [price], preamble=codec.pricing_preamble()))
        self.assertEqual(parsed[0]["unit_cost"], 4.5)
        self.assertEqual(parsed[0]["case_cost"], 54.0)

        sale = {"code": "012000161001", "vendor_sku": "SKU1", "description": "Cola",
                "qty_case": "12", "starts_on": "12/20/2026", "ends_on": "12/31/2026",
                "sale_cost": "4.00", "sale_unit": "EA", "sale_price": "6.99"}
        parsed = codec.parse_sale_file_text(codec.write_table_text(
            codec.SALE_FILE_COLUMNS, [sale], preamble=codec.sale_file_preamble()))
        self.assertEqual(parsed[0]["sale_price"], 6.99)

        mov = {"code": "012000161001", "description": "Cola", "department": "1",
               "category": "BEV", "brand": "KO", "vendor": "UNFI", "cost": "4.50",
               "srp": "7.99", "cogs": "9.00", "gross_profit": "6.98",
               "achieved_margin": "43.7", "applied_margin": "43.7",
               "date_added": "12/15/2026", "date_last_sold": "12/19/2026",
               "sold_6mo": "2", "sold_3mo": "2", "sold_30d": "2", "inactive": ""}
        parsed = codec.parse_movement_text(codec.write_table_text(codec.MOVEMENT_COLUMNS, [mov]))
        self.assertEqual(parsed[0]["sold_6mo"], 2.0)
        self.assertEqual(parsed[0]["category"], "BEV")

        loc = {"code": "1a.1", "description": "Aisle 1 Top", "linear_feet": "2"}
        parsed = codec.parse_locations_text(codec.write_table_text(codec.LOCATION_COLUMNS, [loc]))
        self.assertEqual(parsed[0]["code"], "1a.1")

    def test_counts_reader_header_and_worksheet_fallback(self):
        rows = [{"code": "012000161001", "quantity": "7", "break_pack": "", "description": "Cola",
                 "brand": "KO", "location": "1a.1", "department": "1", "category": "BEV"}]
        text = codec.write_table_text(codec.COUNT_COLUMNS, rows)
        parsed = codec.parse_counts_text(text)
        self.assertEqual(parsed[0]["code"], "012000161001")
        self.assertEqual(parsed[0]["quantity"], 7.0)
        # CoSAT worksheet positional layout: Code, Quantity, Break Pack, Description, Brand, Location
        ws = "Item Code\tQuantity\tBreak Pack\tDescription\tBrand\tLocation\n" \
             "012000161001\t4\t\tCola\tKO\t1a.1\n"
        parsed = codec.parse_counts_text(ws)
        self.assertEqual(parsed[0]["quantity"], 4.0)
        self.assertEqual(parsed[0]["description"], "Cola")

    def test_tlog_roundtrip_and_widths(self):
        self.assertEqual(len(codec.TLOG_SALE_HEADER), 104)
        self.assertEqual(len(codec.TLOG_SALE_LINE), 36)
        self.assertEqual(len(codec.TLOG_RETURN_HEADER), 40)
        self.assertEqual(len(codec.TLOG_RETURN_LINE), 22)
        hdr = {"txn_type": "S", "record_type": "H", "sale_date": "12/19/2026", "sale_no": "7",
               "gross_sale": "19.59", "total_sale": "17.68", "sales_tax_total": "0.50",
               "net_sale": "17.18", "cash_paid_in": "17.68", "sale_time": "8:12 AM",
               "items_in_sale": "4", "cashier": "BR", "register_no": "1",
               "cogs": "11.26", "gross_profit": "5.92"}
        line = {"txn_type": "S", "record_type": "L", "sale_date": "12/19/2026", "sale_no": "7",
                "item_code": "012000161001", "item_internal": "1001", "units_of_sale": "EA",
                "department": "1", "category_code": "BEV", "category_internal": "5",
                "food_item": "Y", "random_weight": "N", "base_price": "7.99",
                "price_used": "7.99", "qty_sold": "1", "extension": "7.99",
                "sales_tax": "0.50", "cogs": "4.50", "gross_profit": "2.69"}
        rh = {"txn_type": "R", "record_type": "H", "return_date": "12/19/2026", "return_no": "1",
              "gross_return": "4.99", "total_return": "4.99", "sales_tax_total": "0.00",
              "net_return": "4.99", "register_no": "1", "cashier": "BR",
              "returned_items": "1", "return_method_code": "1"}
        rl = {"txn_type": "R", "record_type": "L", "return_date": "12/19/2026", "return_no": "1",
              "item_code": "400123461007", "item_internal": "1010", "item_units": "EA",
              "department": "1", "category_code": "DAIRY", "category_internal": "3",
              "food_item": "Y", "random_weight": "N", "price_used": "4.99",
              "qty_returned": "1", "extension": "4.99", "cogs": "3.15"}
        txns = [{"txn_type": "S", "header": hdr, "lines": [line]},
                {"txn_type": "R", "header": rh, "lines": [rl]}]
        text = codec.tlog_text(txns)
        raw_rows = [ln.split("\t") for ln in text.splitlines()]
        self.assertTrue(all(len(r) in (104, 36, 40, 22) for r in raw_rows))
        parsed = codec.parse_tlog_text(text)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["txn_type"], "S")
        self.assertEqual(parsed[0]["header"]["sale_no"], "7")
        self.assertEqual(parsed[0]["header"]["cash_paid_in"], "17.68")
        self.assertEqual(parsed[0]["lines"][0]["item_code"], "012000161001")
        self.assertEqual(parsed[0]["lines"][0]["price_used"], "7.99")
        self.assertEqual(parsed[1]["header"]["return_no"], "1")
        self.assertEqual(parsed[1]["lines"][0]["qty_returned"], "1")

    def test_detect_kind(self):
        self.assertEqual(codec.detect_kind("ITEMS001.TXT"), "items")
        self.assertEqual(codec.detect_kind("ITMCAT.TXT"), "categories")
        self.assertEqual(codec.detect_kind("IPTMP002.TXT"), "pricing")
        self.assertEqual(codec.detect_kind("SAABCD12.TXT"), "sale_file")
        self.assertEqual(codec.detect_kind("IN202612.TXT"), "counts")
        self.assertEqual(codec.detect_kind("tx121926.txt"), "tlog")
        # content-based detection with odd names
        tmp = tempfile.mkdtemp()
        try:
            p = os.path.join(tmp, "weird.txt")
            with open(p, "w") as fh:
                fh.write(codec.write_table_text(codec.CATEGORY_COLUMNS, [
                    {"code": "GROC", "description": "Grocery", "food_item": "Y",
                     "random_weight": "N", "margin": "33"}], preamble=codec.category_preamble()))
            self.assertEqual(codec.detect_kind(p), "categories")
            with open(p, "w") as fh:
                fh.write(codec.write_table_text(codec.ITEM_COLUMNS, [_item_row()],
                                                preamble=codec.item_preamble()))
            self.assertEqual(codec.detect_kind(p), "items")
            with open(p, "w") as fh:
                fh.write(codec.write_table_text(codec.COUNT_COLUMNS, [
                    {"code": "012000161001", "quantity": "3", "description": "x"}]))
            self.assertEqual(codec.detect_kind(p), "counts")
            with open(p, "w") as fh:
                fh.write("\t".join(["S", "H"] + ["x"] * 102) + "\n")
            self.assertEqual(codec.detect_kind(p), "tlog")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class SeedAndLookupTests(TempDBTestCase):
    def test_seed_dirty_demo_contents(self):
        seed = self.sim.seed_dirty_demo(today="2026-12-19")
        self.assertEqual(seed["items"], 18)
        self.assertEqual(seed["categories"], 8)
        self.assertEqual(self.sim.item_count(), 18)
        self.assertEqual(self.sim.category_count(), 8)
        self.assertEqual(len(seed["sales"]), 3)
        self.assertEqual(len(seed["returns"]), 1)
        # duplicate GTIN pair (12-digit UPC and 13-digit EAN variant)
        base = make_gtin("012000161")
        self.assertIsNotNone(self.sim.get_item(base))
        self.assertIsNotNone(self.sim.get_item("0" + base))
        self.assertEqual(canonical_code(base), canonical_code("0" + base))
        # PLU item
        oats = self.sim.get_item(".1001")
        self.assertIsNotNone(oats)
        self.assertEqual(oats["random_weight"], "Y")
        self.assertEqual(oats["item_units"], "LBS")
        # dirty category reference (DAIR is not in categories table)
        mystery = self.sim.find_item(make_gtin("400123456"))
        self.assertEqual(mystery["category_code"], "DAIR")
        cats = {r["code"] for r in self.sim.list_categories()}
        self.assertNotIn("DAIR", cats)
        self.assertIn("dairy ", cats)
        # inactive and negative qty
        old = self.sim.find_item(make_gtin("400123459"), include_inactive=True)
        self.assertEqual(old["active"], "N")
        self.assertIsNone(self.sim.find_item(make_gtin("400123459")))  # inactive hidden
        cheddar = self.sim.find_item(make_gtin("400123463"))
        self.assertEqual(cheddar["qty_on_hand"], -2)
        # alt code lookup
        alt_item = self.sim.find_item("ALT778899")
        self.assertIsNotNone(alt_item)
        self.assertEqual(alt_item["code"], make_gtin("400123458"))
        # 13-digit variant resolves exactly to itself (exact-first rule)
        self.assertEqual(self.sim.find_item("0" + base)["code"], "0" + base)

    def test_seed_sales_totals(self):
        self.sim.seed_dirty_demo(today="2026-12-19")
        s = self.sim.sales_summary()
        self.assertEqual(s["sales_count"], 3)
        self.assertEqual(s["return_count"], 1)
        self.assertGreater(s["sales_total"], 0)
        # TLOG for today should contain 1 sale header + lines and 1 return
        text = self.sim.export_tlog_text("2026-12-19")
        parsed = codec.parse_tlog_text(text)
        self.assertTrue(any(t["txn_type"] == "S" for t in parsed))
        self.assertTrue(any(t["txn_type"] == "R" for t in parsed))


class SaleTests(TempDBTestCase):
    def _load_basic_items(self):
        rows = [
            _item_row(code=make_gtin("500000001"), description="Taxable Cola", unit_cost="4.50",
                      unit_srp="7.99", taxable="Y", qty_on_hand="10", category_code="BEV"),
            _item_row(code=make_gtin("500000002"), description="Milk", unit_cost="3.00",
                      unit_srp="4.99", taxable="N", qty_on_hand="5", category_code="DAIRY"),
            _item_row(code=make_gtin("500000003"), description="Old Item", active="N"),
        ]
        cat_rows = [
            {"code": "BEV", "description": "Beverages", "food_item": "Y", "random_weight": "N", "margin": "33"},
            {"code": "DAIRY", "description": "Dairy", "food_item": "Y", "random_weight": "N", "margin": "30"},
        ]
        self.sim.import_categories_text(codec.write_table_text(codec.CATEGORY_COLUMNS, cat_rows))
        res = self.sim.import_items_text(codec.write_table_text(codec.ITEM_COLUMNS, rows))
        self.assertEqual(res["added"], 3)
        return [r["code"] for r in rows[:2]]

    def test_register_sale_math_and_tlog(self):
        cola, milk = self._load_basic_items()
        res = self.sim.register_sale(
            [{"code": cola, "qty": 1}, {"code": milk, "qty": 2}],
            cashier="BR", member_no="1001", sale_date="2026-12-19", sale_time="8:12 AM")
        # ext: 7.99 + 9.98 = 17.97; member discount 10% on both discountable: .80 + 1.00 = 1.80
        # tax 7% on discounted cola: (7.99-.80)*.07 = .50 ; milk non-taxable
        self.assertAlmostEqual(res["total_discount"], 1.80, places=2)
        self.assertAlmostEqual(res["sales_tax"], 0.50, places=2)
        self.assertAlmostEqual(res["gross_sale"], 18.47, places=2)
        self.assertAlmostEqual(res["total_sale"], 16.67, places=2)
        self.assertAlmostEqual(res["net_sale"], 16.17, places=2)
        self.assertAlmostEqual(res["cogs"], 4.50 + 6.00, places=2)
        self.assertAlmostEqual(res["gross_profit"], res["net_sale"] - res["cogs"], places=2)
        self.assertEqual(res["items_count"], 3)
        # TLOG fields
        text = self.sim.export_tlog_text("2026-12-19")
        raw = [ln.split("\t") for ln in text.splitlines()]
        self.assertEqual(len(raw), 3)
        self.assertEqual(len(raw[0]), 104)
        self.assertEqual(len(raw[1]), 36)
        parsed = codec.parse_tlog_text(text)
        hdr = parsed[0]["header"]
        self.assertEqual(hdr["sale_date"], "12/19/2026")
        self.assertEqual(hdr["sale_no"], "1")
        self.assertEqual(hdr["gross_sale"], "18.47")
        self.assertEqual(hdr["total_sale"], "16.67")
        self.assertEqual(hdr["sales_tax_total"], "0.50")
        self.assertEqual(hdr["net_sale"], "16.17")
        self.assertEqual(hdr["cash_paid_in"], "16.67")
        self.assertEqual(hdr["cashier"], "BR")
        self.assertEqual(hdr["member_no"], "1001")
        self.assertEqual(hdr["items_in_sale"], "3")
        self.assertEqual(parsed[0]["lines"][0]["item_code"], cola)
        self.assertEqual(parsed[0]["lines"][1]["qty_sold"], "2")
        # second sale same day increments sale_no
        res2 = self.sim.register_sale([{"code": milk, "qty": 1}], sale_date="2026-12-19")
        self.assertEqual(res2["sale_no"], 2)
        self.assertAlmostEqual(res2["total_sale"], 4.99, places=2)

    def test_sale_price_window_and_overrides(self):
        cola, milk = self._load_basic_items()
        sale_rows = [{"code": cola, "vendor_sku": "", "description": "Taxable Cola", "qty_case": "",
                      "starts_on": "12/20/2026", "ends_on": "12/31/2026", "sale_cost": "",
                      "sale_unit": "EA", "sale_price": "6.99"}]
        res = self.sim.import_sale_file_text(codec.write_table_text(
            codec.SALE_FILE_COLUMNS, sale_rows, preamble=codec.sale_file_preamble()))
        self.assertEqual(res["matched"], 1)
        # on sale date -> 6.99
        s1 = self.sim.register_sale([{"code": cola, "qty": 1}], sale_date="2026-12-21")
        self.assertEqual(s1["lines"][0]["price"], 6.99)
        # outside window -> 7.99
        s2 = self.sim.register_sale([{"code": cola, "qty": 1}], sale_date="2027-01-02")
        self.assertEqual(s2["lines"][0]["price"], 7.99)
        # manual price override wins even during sale
        s3 = self.sim.register_sale([{"code": cola, "qty": 1, "price": 5.00}],
                                    sale_date="2026-12-21")
        self.assertEqual(s3["lines"][0]["price"], 5.00)
        text = self.sim.export_tlog_text("2026-12-21")
        parsed = codec.parse_tlog_text(text)
        self.assertEqual(parsed[0]["lines"][0]["sale_indicator"], "Y")

    def test_sale_errors(self):
        cola, milk = self._load_basic_items()
        with self.assertRaises(KeyError):
            self.sim.register_sale([{"code": "nope", "qty": 1}])
        with self.assertRaises(KeyError):
            self.sim.register_sale([{"code": make_gtin("500000003"), "qty": 1}])  # inactive
        with self.assertRaises(ValueError):
            self.sim.register_sale([])
        with self.assertRaises(ValueError):
            self.sim.register_sale([{"code": cola, "qty": 0}])

    def test_return_and_tlog(self):
        cola, milk = self._load_basic_items()
        self.sim.register_sale([{"code": cola, "qty": 2}], sale_date="2026-12-19")
        res = self.sim.register_return([{"code": cola, "qty": 1}], return_date="2026-12-19",
                                       method=4)
        self.assertEqual(res["txn_type"], "R")
        self.assertEqual(res["return_no"], 1)
        self.assertEqual(res["return_method"], 4)
        self.assertAlmostEqual(res["extension"] if "extension" in res else res["gross_return"], 8.55, places=2)
        text = self.sim.export_tlog_text("2026-12-19")
        raw = [ln.split("\t") for ln in text.splitlines()]
        widths = sorted(len(r) for r in raw)
        self.assertEqual(widths, [22, 36, 40, 104])
        parsed = codec.parse_tlog_text(text)
        rtx = [t for t in parsed if t["txn_type"] == "R"]
        self.assertEqual(len(rtx), 1)
        self.assertEqual(rtx[0]["header"]["return_method_code"], "4")
        self.assertEqual(rtx[0]["header"]["returned_items"], "1")
        self.assertEqual(rtx[0]["lines"][0]["item_code"], cola)
        # remaining net qty after return = 1
        qty, _ = self.sim.sales_since("0000-00-00", cola)
        self.assertEqual(qty, 1.0)


class ImportExportTests(TempDBTestCase):
    def test_categories_import(self):
        text = "CoPOS Generic Item Category Import,,,\n\n" \
               "Category Code\tDescription\tFood Item\tRandom Weight\tCategory Default Margin\n" \
               "GROC\tGrocery\tY\tN\t33.5\n" \
               "PROD\tProduce\tY\tY\t35\n" \
               "\tNo Code Skipped\tY\tN\t33\n"
        res = self.sim.import_categories_text(text)
        self.assertEqual(res["added"], 2)
        self.assertEqual(res["skipped"], 1)
        self.assertEqual(self.sim.category_count(), 2)
        cats = {r["code"]: r for r in self.sim.list_categories()}
        self.assertEqual(cats["PROD"]["random_weight"], "Y")
        self.assertEqual(cats["GROC"]["margin"], 33.5)
        self.assertEqual(self.sim.category_int("GROC"), 1)
        # update existing
        res = self.sim.import_categories_text(
            "Category Code\tDescription\tFood Item\tRandom Weight\tCategory Default Margin\n"
            "GROC\tGrocery Updated\tY\tN\t32\n")
        self.assertEqual(res["updated"], 1)
        cats = {r["code"]: r for r in self.sim.list_categories()}
        self.assertEqual(cats["GROC"]["description"], "Grocery Updated")

    def test_items_import_defaults_updates_and_rename(self):
        cat_rows = [{"code": "GROC", "description": "Grocery", "food_item": "Y",
                     "random_weight": "N", "margin": "33"}]
        self.sim.import_categories_text(codec.write_table_text(codec.CATEGORY_COLUMNS, cat_rows))
        code = make_gtin("600000001")
        rows = [_item_row(code=code, description="First Name", unit_cost="1.50",
                          unit_srp="2.99", qty_on_hand="4", date_added="12/15/2026")]
        res = self.sim.import_items_text(codec.write_table_text(
            codec.ITEM_COLUMNS, rows, preamble=codec.item_preamble()))
        self.assertEqual(res["added"], 1)
        item = self.sim.get_item(code)
        self.assertEqual(item["description"], "First Name")
        self.assertEqual(item["unit_cost"], 1.5)
        self.assertEqual(item["date_added"], "2026-12-15")
        first_int = item["item_int"]
        # template with blank cells must not erase existing values
        upd = _item_row(code=code, description="", unit_cost="", unit_srp="3.49",
                        qty_on_hand="", brand_code="NEWBR", item_units="")
        res = self.sim.import_items_text(codec.write_table_text(codec.ITEM_COLUMNS, [upd]))
        self.assertEqual(res["updated"], 1)
        item = self.sim.get_item(code)
        self.assertEqual(item["description"], "First Name")
        self.assertEqual(item["unit_cost"], 1.5)
        self.assertEqual(item["unit_srp"], 3.49)
        self.assertEqual(item["brand_code"], "NEWBR")
        self.assertEqual(item["item_int"], first_int)
        self.assertEqual(item["department"], "1")
        # old_code rename
        new_code = make_gtin("600000002")
        ren = _item_row(code=new_code, description="Renamed", old_code=code)
        res = self.sim.import_items_text(codec.write_table_text(codec.ITEM_COLUMNS, [ren]))
        self.assertEqual(res["updated"], 1)
        self.assertIsNone(self.sim.get_item(code))
        renamed = self.sim.get_item(new_code)
        self.assertIsNotNone(renamed)
        self.assertEqual(renamed["description"], "Renamed")

    def test_pricing_import_and_unknown(self):
        code = make_gtin("600000010")
        self.sim.import_items_text(codec.write_table_text(codec.ITEM_COLUMNS, [
            _item_row(code=code, description="Pricing Item", unit_cost="2", unit_srp="3")]))
        rows = [
            {"code": code, "description": "Pricing Item", "unit_cost": "$2.50", "unit_srp": "$4.49",
             "qty_case": "12", "case_cost": "$27.00", "case_retail": "$53.88"},
            {"code": "999999999999", "description": "Ghost", "unit_cost": "1", "unit_srp": "2",
             "qty_case": "", "case_cost": "", "case_retail": ""},
        ]
        res = self.sim.import_pricing_text(codec.write_table_text(
            codec.PRICING_COLUMNS, rows, preamble=codec.pricing_preamble()))
        self.assertEqual(res["matched"], 1)
        self.assertEqual(res["unknown"], ["999999999999"])
        item = self.sim.get_item(code)
        self.assertEqual(item["unit_cost"], 2.5)
        self.assertEqual(item["unit_srp"], 4.49)
        self.assertEqual(item["qty_case"], 12.0)
        self.assertEqual(item["case_cost"], 27.0)

    def test_counts_and_locations_import(self):
        code = make_gtin("600000020")
        self.sim.import_items_text(codec.write_table_text(codec.ITEM_COLUMNS, [
            _item_row(code=code, description="Count Item", qty_on_hand="9")]))
        text = codec.write_table_text(codec.COUNT_COLUMNS, [
            {"code": code, "quantity": "4", "description": "Count Item"},
            {"code": "999999999999", "quantity": "1", "description": "Unknown"},
        ])
        res = self.sim.import_counts_text(text, month="2026-12")
        self.assertEqual(res["matched"], 1)
        self.assertEqual(res["unknown"], ["999999999999"])
        self.assertEqual(self.sim.get_item(code)["qty_on_hand"], 4.0)
        self.assertEqual(self.sim.counts_summary("2026-12")["units"], 4.0)
        loc_text = "Location Code\tDescription\tLinear Feet\n1a.1\tAisle 1\t2\nCOOL\tCooler\t4\n"
        res = self.sim.import_locations_text(loc_text)
        self.assertEqual(res["stored"], 2)
        n = self.sim.conn.execute("SELECT COUNT(*) FROM locations").fetchone()[0]
        self.assertEqual(n, 2)

    def test_exports_roundtrip_and_movement(self):
        seed = self.sim.seed_dirty_demo(today="2026-12-19")
        items_text = self.sim.export_items_text()
        parsed_items = codec.parse_table_text(items_text, codec.ITEM_COLUMNS)
        self.assertEqual(len(parsed_items), 18)
        self.assertEqual({p["code"] for p in parsed_items},
                         {p["code"] for p in self.sim.list_items()})
        # round-trip item file into a fresh simulator
        db2_path = os.path.join(self.tmp, "copy.db")
        sim2 = CoPOSSim(db2_path)
        try:
            cat_parsed = codec.parse_category_text(self.sim.export_categories_text())
            sim2.import_categories_text(self.sim.export_categories_text())
            res = sim2.import_items_text(items_text)
            self.assertEqual(res["added"], 18)
            self.assertEqual(len(cat_parsed), 8)
            # prices preserved
            src = self.sim.find_item(make_gtin("400123461"))
            dst = sim2.find_item(make_gtin("400123461"))
            self.assertEqual(dst["unit_srp"], src["unit_srp"])
            self.assertEqual(dst["qty_on_hand"], src["qty_on_hand"])
            self.assertEqual(dst["date_added"], src["date_added"])
            self.assertEqual(dst["sale_starts"], src["sale_starts"])
        finally:
            sim2.close()
        # movement: Kettle chips sold 2 ten days ago; 30d/3mo/6mo all >= 2
        mov_text = self.sim.export_movement_text(today="2026-12-19")
        mov = {r["code"]: r for r in codec.parse_movement_text(mov_text)}
        self.assertGreaterEqual(mov[make_gtin("400123460")]["sold_30d"], 2.0)
        self.assertGreaterEqual(mov[make_gtin("400123460")]["sold_6mo"], 2.0)
        self.assertEqual(mov[make_gtin("400123459")]["inactive"], "Y")
        # alt-code sale counted under the item's own code
        self.assertEqual(mov[make_gtin("400123458")]["sold_6mo"], 1.0)
        # counts export: snapshot rows = item count; IN-name content parses
        counts_text = self.sim.export_counts_text("2026-12")
        crows = codec.parse_counts_text(counts_text)
        self.assertEqual(len(crows), 18)
        self.assertEqual(self.sim.counts_summary("2026-12")["rows"], 18)
        # pricing export only rows with a price (all demo items have srp)
        price_parsed = codec.parse_pricing_text(self.sim.export_pricing_text())
        self.assertGreater(len(price_parsed), 0)

    def test_export_files_detected_by_name(self):
        self.sim.seed_dirty_demo(today="2026-12-19")
        paths = {
            "items": os.path.join(self.tmp, "ITEMS001.TXT"),
            "categories": os.path.join(self.tmp, "ITMCAT.TXT"),
            "pricing": os.path.join(self.tmp, "IPTMP001.TXT"),
            "counts": os.path.join(self.tmp, "IN202612.TXT"),
            "tlog": os.path.join(self.tmp, "tx121926.txt"),
        }
        with open(paths["items"], "w") as fh:
            fh.write(self.sim.export_items_text())
        with open(paths["categories"], "w") as fh:
            fh.write(self.sim.export_categories_text())
        with open(paths["pricing"], "w") as fh:
            fh.write(self.sim.export_pricing_text())
        with open(paths["counts"], "w") as fh:
            fh.write(self.sim.export_counts_text("2026-12"))
        with open(paths["tlog"], "w") as fh:
            fh.write(self.sim.export_tlog_text("2026-12-19"))
        self.assertEqual(codec.detect_kind(paths["items"]), "items")
        self.assertEqual(codec.detect_kind(paths["categories"]), "categories")
        self.assertEqual(codec.detect_kind(paths["pricing"]), "pricing")
        self.assertEqual(codec.detect_kind(paths["counts"]), "counts")
        self.assertEqual(codec.detect_kind(paths["tlog"]), "tlog")

    def test_import_file_by_detection(self):
        self.sim.seed_dirty_demo(today="2026-12-19")
        items_path = os.path.join(self.tmp, "ITEMS111.TXT")
        existing = self.sim.find_item(make_gtin("400123460"))
        new_code = make_gtin("700000001")
        rows = [
            _item_row(code=existing["code"], description=existing["description"],
                      unit_cost="1.85", unit_srp="4.99", category_code="CHIP"),
            _item_row(code=new_code, description="Brand New Item", unit_srp="3.99",
                      unit_cost="2.00", category_code="GROC"),
        ]
        with open(items_path, "w") as fh:
            fh.write(codec.write_table_text(codec.ITEM_COLUMNS, rows, preamble=codec.item_preamble()))
        res = self.sim.import_file(items_path)
        self.assertEqual(res["kind"], "items")
        self.assertEqual(res["updated"], 1)
        self.assertEqual(res["added"], 1)
        self.assertEqual(self.sim.item_count(), 19)
        self.assertEqual(self.sim.get_item(new_code)["description"], "Brand New Item")
        # unknown extension falls back on content
        odd_path = os.path.join(self.tmp, "mystery.dat")
        with open(odd_path, "w") as fh:
            fh.write(codec.write_table_text(codec.CATEGORY_COLUMNS, [
                {"code": "BULK", "description": "Bulk Foods", "food_item": "Y",
                 "random_weight": "Y", "margin": "35"}], preamble=codec.category_preamble()))
        res = self.sim.import_file(odd_path)
        self.assertEqual(res["kind"], "categories")
        self.assertEqual(res["updated"], 1)  # BULK exists in demo -> update


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="copos-sim-cli-")
        self.db = os.path.join(self.tmp, "copos.db")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, *args):
        proc = subprocess.run([sys.executable, os.path.join(HERE, "copos_sim_cli.py"),
                               "--db", self.db, *args],
                              capture_output=True, text=True, timeout=60)
        return proc

    def test_cli_init_sale_export_flow(self):
        p = self._run("init", "--demo", "--today", "2026-12-19")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("Seeded dirty demo data", p.stdout)
        p = self._run("list-items", "--search", "chips")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("chip", p.stdout.lower())
        p = self._run("sale", "012000161001:1", ".1001:0.5", "--date", "2026-12-19")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("Sale #", p.stdout)
        p = self._run("summary")
        self.assertIn("Sales: 4", p.stdout)
        out_items = os.path.join(self.tmp, "out", "ITEMS001.TXT")
        p = self._run("export", "items", out_items)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(os.path.isfile(out_items))
        out_tlog = os.path.join(self.tmp, "out", "tx121926.txt")
        p = self._run("export", "tlog", out_tlog, "--date", "2026-12-19")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("Wrote tlog", p.stdout)
        p = self._run("detect", out_items, out_tlog)
        self.assertIn("items", p.stdout)
        self.assertIn("tlog", p.stdout)
        # fresh empty DB
        self.db = os.path.join(self.tmp, "empty.db")
        p = self._run("init")
        self.assertIn("Initialised empty", p.stdout)

    def test_cli_import_bad_file(self):
        self._run("init")
        p = self._run("import", os.path.join(HERE, "README.md"))
        # non-existent files error normally; create a junk file
        junk = os.path.join(self.tmp, "junk.txt")
        with open(junk, "w") as fh:
            fh.write("hello world\n")
        p = self._run("import", junk)
        self.assertEqual(p.returncode, 1)
        self.assertIn("ERROR", p.stdout)


class GuiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="copos-sim-gui-")
        self.db_path = os.path.join(self.tmp, "copos-gui.db")
        try:
            import tkinter as tk
            root = tk.Tk()
            root.withdraw()
            root.destroy()
        except Exception as exc:  # noqa: BLE001 - headless skip
            shutil.rmtree(self.tmp, ignore_errors=True)
            self.skipTest(f"no display available for Tk: {exc}")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _pump(self, app, seconds=0.15):
        import time
        end = time.time() + seconds
        while time.time() < end:
            app.update()
            time.sleep(0.01)

    def test_gui_register_and_screens(self):
        import sim_app
        app = sim_app.SimApp(db_path=self.db_path, demo=True, today="2026-12-19")
        try:
            self._pump(app)
            self.assertEqual(app.screen, "main_menu")
            # navigate menus by invoking real buttons
            app.show_register()
            self._pump(app)
            self.assertEqual(app.screen, "register")
            app.code_var.set("012000161001")
            app.qty_var.set("2")
            app.member_var.set("")
            line = app.ring_item()
            self._pump(app)
            self.assertIsNotNone(line)
            self.assertEqual(app.sale_list.size(), 1)
            receipt = app.tender_sale("cash")
            self._pump(app)
            self.assertIsNotNone(receipt)
            self.assertEqual(receipt["sale_no"], 2)  # one demo sale exists today; other sales are on earlier dates
            self.assertIn("SALE #2", app._last_receipt)
            self.assertEqual(app.sale_list.size(), 0)
            # unknown item does not crash
            app.code_var.set("NOPE-123")
            self.assertIsNone(app.ring_item())
            self.assertIn("UNKNOWN", app.status_var.get())
            # items screen + search
            app.show_items()
            self._pump(app)
            rows = app.refresh_items("chips")
            self.assertGreater(len(rows), 0)
            self.assertGreater(len(app.items_tree.get_children()), 0)
            # categories
            app.show_categories()
            self._pump(app)
            self.assertEqual(len(app.cats_tree.get_children()), 8)
            # inventory + counts export
            app.show_inventory()
            self._pump(app)
            self.assertEqual(len(app.inv_tree.get_children()), 18)
            out_counts = os.path.join(self.tmp, "IN202612.TXT")
            res = app.do_export("counts", out_counts, month="2026-12")
            self.assertEqual(res["kind"], "counts")
            self.assertTrue(os.path.isfile(out_counts))
            # exports
            out_items = os.path.join(self.tmp, "ITEMS001.TXT")
            app.do_export("items", out_items)
            out_tlog = os.path.join(self.tmp, "tx121926.txt")
            app.do_export("tlog", out_tlog)
            out_move = os.path.join(self.tmp, "MOVEMENT.TXT")
            app.do_export("movement", out_move)
            for p in (out_items, out_tlog, out_move):
                self.assertTrue(os.path.isfile(p) and os.path.getsize(p) > 0)
            # import round-trip: counts file from our own export
            app.show_import()
            self._pump(app)
            res = app.do_import_file(out_counts)
            self.assertEqual(res["kind"], "counts")
            self.assertEqual(app._last_import_result["matched"], 18)
            # import a modified item file (new item)
            modified = os.path.join(self.tmp, "ITEMS002.TXT")
            with open(out_items, "r", encoding="utf-8") as fh:
                text = fh.read()
            text += "\t".join(["777777770007", "GUI Imported Item", "1", "GROC", "", "",
                               "", "1.00", "33", "2.99", "", "", "", "", "", "", "8 oz",
                               "EA", "Y", "N", "Y", "Y", "N", "Y", "GUI IMPORTED ITEM"] +
                              [""] * (74 - 25)) + "\n"
            with open(modified, "w", encoding="utf-8") as fh:
                fh.write(text)
            res = app.do_import_file(modified)
            self.assertEqual(res["kind"], "items")
            self.assertEqual(res["added"], 1)
            self.assertGreaterEqual(res["updated"], 18)
            self.assertIsNotNone(app.db.get_item("777777770007"))
            # pricing screen
            app.show_pricing()
            self._pump(app)
            self.assertEqual(app.screen, "pricing")
            # back to main menu
            app.show_main_menu()
            self._pump(app)
            self.assertEqual(app.screen, "main_menu")
        finally:
            app._on_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
