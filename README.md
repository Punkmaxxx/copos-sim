# CoPOS Sim (clean-room test double)

A **local simulator of the CoPOS point-of-sale data interfaces** for testing
the [copos-bridge](../copos-bridge) translation layer without touching real
store data or a real CoPOS server.

> **Not affiliated with CoPOS.** This is an original, clean-room implementation
> of CoPOS's *publicly documented* tab-delimited file layouts (item template,
> categories, pricing, sale file, movement report, inventory counts, in-store
> locations and the `txMMDDYY.txt` transaction log). No CoPOS code, binaries,
> templates or proprietary data are included. It is a test harness, not a POS.

It comes with:

- A **retro green-screen Tkinter GUI** (`sim_app.py`) mirroring CoPOS's classic
  menu paths (1 Register, 4.1 Item Database, 4.2 Item Categories, 6.1 Inventory
  Count, 8.9 Pricing/Sale files, 10.6.1 File Import, 10.6.2 File Export).
- A **headless CLI** (`copos_sim_cli.py`) for scripted tests/CI.
- A **SQLite database** (`copos_sim_db.py`) holding items with all 74 CoPOS
  template fields, categories, locations, sales headers/lines, count snapshots,
  import log and store meta.
- **Dirty demo data** (`init --demo`) to exercise the bridge's normalisation:
  - duplicate GTIN as 12-digit UPC and 13-digit EAN variants
  - PLU items (`.1001` random-weight LBS, 4-digit `1002`)
  - alternate item code lookup (`ALT778899` → item 400123458007)
  - item pointing at a missing category (`DAIR`), category code with trailing
    space (`"dairy "`), lower-case item category reference (`"chip "`)
  - inactive item, negative QOH, blank cost/brand, lowercase description
  - demo sales on three dates and a return (TLOG + movement windows)

## Requirements

- Python 3.10+ (3.14 tested) — stdlib only (`tkinter`, `sqlite3`).
- No CoPOS installation, network, or credentials.

## Quick start

```bash
cd copos-sim

# CLI: seed a demo database, list items, ring a sale, export files
python3 copos_sim_cli.py --db /tmp/copos.db init --demo --today 2026-12-19
python3 copos_sim_cli.py --db /tmp/copos.db list-items --search chips
python3 copos_sim_cli.py --db /tmp/copos.db sale 012000161001:1 .1001:0.5 --date 2026-12-19
python3 copos_sim_cli.py --db /tmp/copos.db export items /tmp/out/ITEMS001.TXT
python3 copos_sim_cli.py --db /tmp/copos.db export tlog /tmp/out/tx121926.txt --date 2026-12-19

# GUI (seeds dirty demo data in ./copos-sim.db on first run)
python3 sim_app.py --demo
```

Default DB is `./copos-sim.db` (git-ignored); use `--db PATH` for any test DB.

### GUI menu map (mirrors CoPOS numbering)

| Menu | Screen | What it does |
| --- | --- | --- |
| `1) Register` | Register | Scan/type code + qty (+ optional member # and cashier); Ring item, Tender — Cash/Card, Clear sale; live totals; sale number increments per date; unknown/inactive items rejected |
| `4.1) Item Database` | Items | Search/filter items table (all key item fields); inactive rows dim, negative QOH red |
| `4.2) Item Categories` | Categories | View categories with internal numbers |
| `6.1) Inventory Count` | Inventory | View QOH list; **6.1.3 Export Count File (INYYYYMM.TXT)** writes current QOH for all items and snapshots counts |
| `8.9) Pricing / Margin` | Pricing | **8.9.9 Import Price File (IPTMP###.TXT)**, **8.9.8 Import Sale File (SA######.TXT)** |
| `10.6.1) File Import` | Import | Categories (`ITMCAT.TXT`), Items (`ITEMS###.TXT`), Counts (`INYYYYMM.TXT`), Locations, or auto-detect any file |
| `10.6.2) File Export` | Export | 6.8 Item Export (`ITEMS001.TXT`), 4.2 Categories (`ITMCAT.TXT`), Pricing (`IPTMP001.TXT`), 6.21 Movement report, 6.1.3 Counts (`INYYYYMM.TXT`), Transaction Log (`txMMDDYY.TXT`) |
| `0) Exit` | — | Close simulator |

All logic is in `copos_sim_db.py`; GUI methods (`show_register`, `ring_item`,
`tender_sale`, `do_import_file`, `do_export`, …) are directly testable without
dialog boxes.

## CLI reference

```
python3 copos_sim_cli.py [--db PATH] <command> ...

init [--demo] [--today YYYY-MM-DD]     create/initialise DB; --demo seeds dirty data
reset                                  clear all data (keeps store meta defaults)
import FILE...                         import by filename/content detection
export {items,categories,pricing,movement,counts,tlog} [OUT]
                                       write a CoPOS-format file (defaults to canonical name)
                                       counts: --month YYYY-MM   tlog: --date YYYY-MM-DD
list-items [--search TEXT]             list/search items
show-item CODE                         show every non-empty field of one item
categories                             list categories
sale CODE[:QTY] ... [--cashier BR] [--member NO] [--tender cash|card] [--date YYYY-MM-DD]
return CODE[:QTY] ... [--cashier BR] [--date YYYY-MM-DD] [--method 1]
summary [--date YYYY-MM-DD]            sales/item count overview
detect FILE...                         detect CoPOS file kind
```

## Supported file formats

| File | Kind | Import behaviour | Export |
| --- | --- | --- | --- |
| `ITEMS###.TXT` | items (74-col template) | Required code + description; new items get defaults (dept 1, EA, food Y, flags, qty 0, next internal#); existing items update non-empty cells only; `Old Item Code` renames with collision check; re-import of same code updates in place | `export items` writes 3 preamble rows + 74-col header + all items (round-trips through `import`) |
| `ITMCAT.TXT` | categories (5 cols) | New/updated by code; code truncated to 8, description to 30; internal numbers assigned | `export categories` |
| `IPTMP###.TXT` | pricing (7 cols) | Matches by exact code then canonical GTIN; updates non-null cost/SRP/qty-case/case fields; unknown codes reported | `export pricing` (rows with cost/SRP) |
| `SA######.TXT` | sale file (9 cols) | Matches by code or vendor SKU; sets `sale_price`, `sale_cost`, `sale_starts`, `sale_ends`; register uses sale price inside the date window | — |
| `INYYYYMM.TXT` | counts | Matches by code (canonical fallback); sets QOH; snapshots counts for the month derived from filename; unknown codes reported | `export counts` (header `Item Code, Quantity, Break Pack, Description, Brand, Location, Department, Category`), snapshots current QOH |
| Movement report | 18 cols | Not imported (export-only benchmark) | `export movement` computes 6-month / 3-month / 30-day net quantities (sales minus returns), COGS, gross profit, margins, last-sold, inactive from sales history and today's date |
| `txMMDDYY.txt` | TLOG | Not imported (generated at register) | `export tlog` emits S H (104 fields), S L (36), R H (40), R L (22) from stored sales/returns; default date = latest sale date |
| Location file | 3 cols | Upserts locations table | — |

### Register/tax/discount model (simplified)

- Retail = active `sale_price` inside `sale_starts..sale_ends` (inclusive; blank
  start/end means open-ended) else `unit_srp`; explicit line `price` overrides.
- Member discount = `member_discount_rate` meta (default 10%) on lines when a
  member number is provided and item `discountable = Y`.
- Tax = `tax_rate` meta (default 7%) on discounted line extension when item
  `taxable = Y`.
- Totals: `gross_sale = pre-tax extensions + tax`; `total_sale = gross − discounts`;
  `net_sale = total_sale − tax`; `cogs = qty × unit_cost`;
  `gross_profit = net − cogs`; `items_count = rounded units`.
- Returns: `register_return` uses current `unit_srp` (or supplied price),
  records `return_method_code` (1 cash, 2 card, 3 EBT, 4 store credit);
  returns are separate `R` TLOG records.
- Sales do **not** decrement `qty_on_hand` (stock is adjusted only by count
  imports / count snapshots). This mirrors the test-harness purpose (compare
  counts, not simulate inventory depletion).

## Tests

```bash
python3 -m unittest test_copos_sim -v                    # 22 tests (GUI skipped headless)
xvfb-run -a python3 -m unittest test_copos_sim -v        # includes GUI smoke
```

Coverage: codec round trips (74-col items incl. duplicate Keyword headers,
positional fallback, categories/pricing/sale/movement/locations/counts, TLOG
field widths), file-kind detection, dirty seed contents & lookup rules, sale
math/tax/member discount/price window/overrides/errors, returns, category and
item import/update/rename/defaults, pricing/sale/count/location imports,
export round-trips and movement windows, CLI flow, Tk GUI register + screens.

## Project structure

| File | Purpose |
| --- | --- |
| `copos_codec.py` | Standalone TSV layout codecs and TLOG field maps (full 104/36/40/22 names), table/TLOG readers-writers, `detect_kind` |
| `copos_sim_db.py` | `CoPOSSim` SQLite store: schema, imports/exports, register/return, movement windows, count snapshots, dirty demo seed, lookup tolerance |
| `copos_sim_cli.py` | Headless CLI |
| `sim_app.py` | Retro green-screen Tkinter clone GUI (menu paths, register, tables, import/export with logs) |
| `test_copos_sim.py` | 22 offline tests incl. Tk GUI smoke |
| `copos-sim.db` | Runtime DB (git-ignored) |

## Known simplifications

- It's a data-interface test double, not a full CoPOS clone: no cash drawer,
  tenders beyond cash/card/check mapping, member accounts, pricing schemes,
  multi-register sync, FTP/SPINS, labels, or the original CoPOS runtime.
- Transaction-log dates follow the published `MM/DD/YYYY` spec; internal DB
  dates are ISO (`YYYY-MM-DD`) and converted on export.
- Category internal numbers are assigned sequentially by this simulator (real
  CoPOS numbers come from its own database).
- Item template import treats blank cells as "leave unchanged" and requires a
  non-blank code; description-less new items are imported with a note.
- `INYYYYMM.TXT` layout is this simulator's own header-documented layout (the
  CoPOS manual fixes only the filename); `copos-bridge` reads it plus the
  CoSAT worksheet layout.
- Category code/description length limits (8/30) are enforced on category
  import; item description length is not truncated.

No license file is included. All rights reserved by the author unless a
license is added.

See `HANDOFF.md` for architecture, verification status and integration notes.
