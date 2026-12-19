# CoPOS Sim — HANDOFF

## Purpose

Clean-room, CoPOS-compatible simulator used to test
[`copos-bridge`](../copos-bridge) exports/imports without real CoPOS or real
store databases. It implements the *published* CoPOS data interfaces:

- 74-column Item Template (`ITEMS###.TXT`) reader/writer
- `ITMCAT.TXT` category import/export
- `IPTMP###.TXT` price-change import (and an export counterpart)
- `SA######.TXT` sale-file import
- 18-column movement report export (6-month / 3-month / 30-day windows)
- `INYYYYMM.TXT` count export/import (+ CoSAT worksheet count layout fallback)
- Location file import
- `txMMDDYY.txt` Transaction Log export (S H 104 / S L 36 / R H 40 / R L 22
  fields, May 2021 TLOG specification)
- Register sale / return with totals that populate the TLOG

Not affiliated with CoPOS. No CoPOS code/binaries/templates are bundled. See
`copos-bridge/HANDOFF.md` for the public source URLs used when building the
codecs.

## Architecture

```
sim_app.py (Tk green-screen GUI) ─┐
copos_sim_cli.py (argparse CLI) ──┼─► copos_sim_db.CoPOSSim (SQLite) ─► files
test_copos_sim.py (unittest) ─────┘          │
                                             └─ copos_codec.py (tsv/TLOG codecs)
```

- **Model first**: all logic is in `copos_sim_db.py`; `copos_codec.py` holds
  standalone file layouts/readers/writers; GUI and CLI are thin layers.
- **DB tables** (`CoPOSSim.__init__`):
  - `items` — `code` PK + all 74 template keys except `code`/`old_code` as
    columns (numeric/date fields coerced; `item_int` internal number), plus
    `created_at`, `updated_at`.
  - `categories` — code, description, food/random-weight, margin,
    `category_int` (sequential), updated_at.
  - `locations` — location_code, description, linear_feet.
  - `sales_headers` — txn_type S/R, ISO sale_date, txn_no, register_no,
    cashier, member fields, gross/discount/total/tax/net, items_count, cogs,
    gross_profit, void_flag, tender, sale_time, return_method,
    seconds_to_ring, created_at; unique `(txn_type, sale_date, txn_no, register_no)`.
  - `sales_lines` — txn_type, sale_date, txn_no, line_no, register_no,
    item_code, item_int, qty, price_used, base_price, extension, sales_tax,
    cogs, gross_profit, discount, sale_indicator, department, category_code,
    food/random_weight, units_of_sale; unique per transaction+line.
  - `counts` — snapshot per (count_month, code).
  - `meta` — `store_name`, `tax_rate` (7.0), `member_discount_rate` (10.0),
    `next_category_int`; `import_log` audit table.
- **Lookup** (`find_item`): exact code → `alt_code` → PLU dot/zero-padding
  variants → zero-padded GTIN canonical equivalence; inactive items hidden
  unless `include_inactive=True`. Exact match always wins (e.g. a 13-digit
  variant resolves to itself, not its 12-digit sibling).
- **Import semantics**: blank cells never erase existing values; new items get
  defaults; `old_code` renames when the new code is free; category
  code/description truncated to 8/30 chars; pricing matches exact code then
  canonical GTIN; sale file matches code or vendor SKU; counts set absolute QOH
  and snapshot.
- **TLOG export**: `_tlog_txns(sale_date)` reads headers for the date, maps
  them into the documented TLOG field-name dicts, attaches ordered lines
  (joined via `category_int` for category internal numbers), and serialises
  through `copos_codec.tlog_text` (each row exactly 104/36/40/22 fields).
  Sale headers map `cash_paid_in`/`credit_card_paid_in`/`check_paid_in` by
  tender; `gross_sale` includes tax per the spec's example arithmetic.
- **Movement export**: computes net quantities (sales − returns) since
  today−183/−92/−30 days; COGS at current unit cost; gross profit/margins;
  `date_last_sold` from the latest line; `inactive` = Y when `active` = N.
- **Counts export**: writes a header row + current QOH per item, snapshots
  into `counts` for the month.
- **Dirty seed** (`seed_dirty_demo`): 8 categories (incl. code `"dairy "` with
  trailing space and an over-length description), 3 locations, 18 items
  (12/13-digit duplicate GTIN pair, `.1001` LBS PLU, 4-digit PLU `1002`,
  `ALT778899` alt-code alias, missing category `DAIR`, lower-case category
  `"chip "`, inactive item, negative QOH, blank cost/brand, lowercase
  description, valid check digits generated with `make_gtin`, invalid? no —
  all generated valid), plus 3 sales on different dates (today with member
  discount + weighted line, 10 days ago with alt-code scan, 40 days ago) and
  1 return today.
- **GUI**: dark CRT palette (`#03150a` / `#4dff9a`), monospace font, header
  status, content frame rebuilt per screen, bottom `choice_bar` buttons, status
  strip. Test-friendly methods: `show_register`, `ring_item`, `tender_sale`,
  `clear_sale`, `refresh_items`, `refresh_categories`, `refresh_inventory`,
  `do_import_file`, `do_export`, `export_text`, `default_export_name`.
  Cart preview recomputes totals (gross/discount/tax/total) from cart entries;
  sale writes only on tender.

## Verification status

- `xvfb-run -a python3 -W error::ResourceWarning -m unittest test_copos_sim -v`
  → 22 tests pass (codecs, TLOG widths/round trip, detection, dirty seed,
  lookups, sale math/TLOG, price window/override, errors, returns, imports,
  exports/movement, round trip via export→fresh sim import, CLI flow, GUI
  register/screens/import/export).
- GUI screenshots captured under Xvfb and inspected: main menu, register,
  items table — readable, aligned, no clipped/overlapping widgets. (The `X`
  visible in captures is the X11 cursor.)
- Cross-repo round trip lives in `../copos-bridge/test_integration_copos_sim.py`
  (1 test, passes with this repo present):
  bridge export → sim demo import/update → sale + PLU sale → sim exports
  (items/categories/movement/counts/TLOG) → bridge re-import + match plan +
  counts comparison + apply into fresh fixture.

## Pitfalls / lessons

- **Keyword columns are duplicated headers**: the item template has seven
  columns all labelled `Keyword`. The codec header mapper assigns them
  positionally to `keyword1..keyword7` via a usage counter; don't map by
  label alone or all rows collapse to keyword1.
- **Items template contains Sale Unit Price / Starts On / Ends On**, so naive
  file sniffing classified items as `sale_file`. Detection now checks for
  item-template headers (`Item Category Code` or `Department #`) first. Same
  fix applied to both repos' codec copies.
- **Distinct NULL vs blank dates**: newly imported items initially stored
  empty date columns as SQLite NULL while seeded rows used `''`, causing
  export/import round-trip mismatches. New-item inserts now coalesce every
  textual item column to `''` and numeric fields to NULL when not supplied.
- **`find_item` and inactive items**: `find_item` hides inactive rows by
  default; tests inspecting inactive demo items must pass
  `include_inactive=True` or use `get_item`.
- **Sale number per date**: `txn_no` restarts per date and per txn type
  (`S`/`R`) — tests expecting `sale_no` must count only same-day sales.
- **Seed overlaps with bridge fixture codes**: the dirty demo deliberately
  shares GTINs with common test fixtures (`012000161001`, `400123456...`,
  `.1001`), which exercises update-vs-add paths in the integration test; keep
  those overlaps in mind when changing seed codes (integration assertions
  `added=4 updated=3`, 22 items depend on them).
- **TLOG safety**: `parse_tlog_text` tolerates ragged rows/orphan lines; the
  bridge parser preserves line numbers and raw fields for debugging. Field
  order lists are 0-based arrays whose positions match the spec's 1-based
  field numbers (index 0 = txn type, index 1 = H/L).
- **GUI tests**: use `xvfb-run`; a real Tk window is created (no `withdraw`) so
  button/layout geometry is exercised. Close via `app._on_close()` to commit
  and close the SQLite connection (otherwise ResourceWarnings / lingering WAL).
- **Item export/import idempotence**: export writes all 74 columns; importing
  that file back updates every item with identical values (`updated=N`), which
  is expected (CoPOS template imports are upserts).

## How to extend

1. **New CoPOS file layout**: add column spec + parser/writer to
   `copos_codec.py` (mirror in `copos-bridge/copos_formats.py` if the bridge
   must read it), add a `detect_kind` rule, wire into `import_file`/CLI/GUI.
2. **More register realism**: split-tender fields, percent discounts beyond
   member, two-tier tax fields (TLOG has high/low rate fields already),
   void/rerun sales (`void_flag`, `rerun_from_void`), gift certificates/IOU
   fields all exist in the TLOG layout dicts — extend `register_sale` and the
   header/line mapping in `_tlog_txns`.
3. **Inventory movement on sales** (optional): decrement `qty_on_hand` in
   `register_sale` if you want count reconciliation after sales; currently
   left intact on purpose so count comparisons are stable.
4. **Import TLOG into the simulator**: currently export-only; a parser exists
   in `copos_codec.parse_tlog_text` if you want to replay transaction logs
   into the sim DB.
5. **Catalog template import**: add a codec spec (already present in bridge
   `copos_formats.py`/tests) if simulator should accept vendor catalogs.
