# CoPOS Sim — HANDOFF

## Purpose

Clean-room, blue-screen CoPOS-style simulator + test double for
[`copos-bridge`](../copos-bridge), without real CoPOS or store modifications.
Built from CoPOS's published templates, the CoPOS Manual Draft (2012) and the
public CoPOS Reports screenshots/knowledge-base pages (screenshots at
`https://copos.com/resources/copos-reports/` e.g.
`.../2026/09/Screenshot_Main-Menu.jpg`, `Screenshot_1.1.jpg`,
`.../2024/05/Screenshot_4.1.jpg`, `Screenshot_4.2.jpg`,
`.../2026/02/Screenshot_6.1.2.jpg`, `Screenshot_8.1.jpg`).

Two **data sources** share one UI/CLI surface:

1. **CoPOS database** (`CoPOSSim`, read/write) — simulator SQLite DB. Import
   store CoPOS exports here, ring sales, edit items/categories/locations/
   pricing/counts, run reports.
2. **App database** (`AppCatalogSource`, **READ-ONLY**) — CoPOS-style view over
   the user's `barcode-inventory` labeled SQLite databases
   (`../barcode-inventory/databases`, `--app-db DIR`, or `$BARCODE_DB_DIR`).
   Shows the app catalog in the same CoPOS screens ("conversely"), with a
   `Source DB` column; all writes/sales/imports/backups are refused.

Not affiliated with CoPOS. No CoPOS code, binaries or templates are bundled.

## CoPOS 4.4 reference screens, key commands, Controller and two-system audit (2026-12-31 — latest)

Built from the public CoPOS corpus catalogued in the `copos-system-master` skill (snapshot 2026-12-31; PUBLIC / PUBLIC CORPUS / OBSERVED / PROBED evidence classes are recorded there — this is still a clean-room simulator, not CoPOS software).

- **Shared reference text** — new `copos_reference.py` (local Qt/Tk) and `web/public/co-pos/lib/reference.js` (web) carry the same 33 public CoPOS reference screens: 4.11 Employees / `EMPS####.TXT`, 6.21 Export Items / `ITEMS###.TXT`, 6.26 Import Ingredients, 8.8.1 CAP/TPR, 8.8.2 TPR, 8.9.8 Process Sale Files (`SA######.TXT`), 8.9.9 Process Price Change Files (`IPTMP###.TXT`), 9.4 server devices (15 stations max), 9.5 stations 100-114 / CoTERM key, 9.8 file transfer paths (`C:` POS / `D:` USB + #288/#328), 9.15 Daily Export table (USB / `EXPORTD`), 9.16/9.17 email export tables (PDF/XLS, #257), 9.20 path map, 9.22 MPMTS, 9.24 custom templates, 10.5 CoSAT / 10.14 Remote Register / 10.17 rename sales files / 10.20 controller status / 10.28 channel #115 / 10.30 USB file list / 10.31 Companion, 11.10 export filenames, 13.1-13.6 Controller (status/cloud/upgrade/power/more), and version/signed-on text.
- **Identical key commands on local Qt, local Tk and web** — `F10` Help, `.v` Version/License (4.4; 4.1 June 2017 → 4.4; 4.2/4.3 never officially released; DataTree/MUMPS lineage), `.o` export filenames (11.10), `ON` signed-on/station status (login `ON`, server device 1, station `100`, N1 Internet only / N2 private CoTERM, Companion 10.31 vendor-managed), `13` / `controller` / `Ctrl+Alt+F2` Controller screen (server console, 100-114, device #115 FUNCTIONAL simulated, `COOP-*.lzh` 60-day backups, Backup Now takes CoPOS offline), `.q`/`12` log out. Menu numbers/aliases (`9.4`, `9.8`, `10.20`, `13.1`, `13.6`, …) type from any prompt and appear as clickable lines on the matching menus. Reference pages return to the screen that opened them (Controller → Back returns Controller).
- **Reference-screen menu coverage** — Database 4.11; Inventory 6.21/6.26; Pricing 8.8.1/8.8.2/8.9.8/8.9.9; System 9.4/9.5/9.8/9.15/9.16/9.20/9.22/9.24; Other 10.5/10.10/10.14/10.17/10.20/10.28/10.30/10.31; Main 13 Controller. All of these are honest reference/summary pages: no live CoPOS API, network, email, USB, vendor Companion or cloud call is made.
- **Option 3.21 Daily Sales (Movement) By Item** — local `CoPOSSim.export_daily_movement_text(from, to)` and web `handleSimReport/kind=daily` + `handleSimExport/kind=daily` (`DAILYMOVEMENT.TXT`); local CLI `export daily [--from-date --to-date]`. The 43-column output is the same tab layout parsed by `copos-bridge` (`parse_daily_movement_report`: Qty Sold / Qty Spoiled / SRP / cost / profit / sale fields); sales come from net non-voided sales lines for the period, Qty Spoiled is 0 (the simulator has no waste stream), and App-source mode report shows the no-sales note / export returns 403. This closes the loop **simulator → movement report → bridge daily shelf-first/spoilage-aware deduction**.
- **Option 10.10 App ↔ CoPOS Catalog Audit (clean-room)** — new `copos_reconcile.py` and `web/public/co-pos/lib/reconcile.js` compare the barcode-inventory App source with the CoPOS item database using exact + PLU alias matches (`canonical_code` + `plu_crosscheck_candidates`). Reports app items missing from CoPOS (→ Export / bridge export), CoPOS-only active items and movers with 6-month sales (→ bridge Import / Default staging), and cost/SRP/description mismatches (→ bridge Import overwrite or Populate from CoPOS). Works in both CoPOS and App source modes; summary lines and sections in report screen, plus `execute_menu_command("10.10")`/CLI tests.
- **Verification:** copos-sim Tk **47/47** (new `CoPOSFidelityTests`: 3.21 export, reference/global commands, reconcile/PLU), Qt **40/40** (new reference/controller/3.21/10.10 UI test), web **173/173** including `copos-fidelity.test.mjs` (3 tests) and the daily report/export handler test; web shell **`spoiled-rotten-shell-v83`** adds reference/reconcile to the offline SHELL list.

## Shared workflow user permissions sync (2026-12-30 — latest)

- Synced canonical `suiteqt/workflow_ui.py` from `pyside6-conversion` so the simulator workflow Users dialog shows the grouped per-user permission toggles/reset behavior. No simulator logic change; tests **44/44** (6 skipped), Qt **39/39**.
## Alphabetical reference database list (2026-12-29)

- `copos_sources.AppCatalogSource._ordered_db_paths` ignores legacy `order.json` and orders reference database labels alphabetically (case-insensitive), so desktop and web simulator source/database dropdowns are A–Z. The shared `/api/copos/app-source` query sorts `label COLLATE NOCASE`.
- Tests: `test_copos_sim.py` **44/44** (6 skipped; new `test_app_source_database_labels_are_sorted_alphabetically`).
## PySide6 desktop UI port-back (2026-12-24)

- **One consistent dropdown arrow (2026-12-25):** shared `suiteqt/theme.py` gives combo boxes and menu buttons matching bundled arrow images (`QComboBox::down-arrow` / `::menu-indicator`, native indicator hidden, `suiteqt/assets/arrow-{down,up}-{light,dark}.png (the up variants drive QSpinBox/QDoubleSpinBox counters too)`); `menu_button()` strips literal `▾`/`▼` so exactly one arrow shows. CoPOS Sim keeps its blue terminal QSS and single native combo arrows; tests suiteqt 54/54, sim Qt 39/39.
- **PLU reference cross-check for zero-padded UPCs (2026-12-28):** `find_item()` treats numeric codes with **5+ leading zeros** as possible PLU translations when exact/alt/GTIN/PLU matches fail: checks last 3–6 digits, `.PLU` forms AND the scale-style PLU reference prefix dropping one trailing digit from significant 4/6/8-digit forms (`000000800235 → 80023`, `000000506670 → 50667`, `000000003032 → 303`). Scanning those resolves CoPOS `80023` / `50667` / `303`; prior examples `000000050128 → 50128`, `000000050111 → 50111` still pass; normal GTINs and codes with fewer than five leading zeros are unchanged. Tests: `test_copos_sim.py` **44/44**.
- **`sim_app.py` launches the PySide6 (Qt 6 Widgets) UI by default** via
  `copos_sim_qt.app.main()`; the Tk module stays importable (`test_copos_sim.py`
  imports its classes unchanged) and is the one-release escape hatch
  (`--legacy-tk`, `GROCERY_UI=tk` / `tkinter`; PySide6 import failure warns and
  falls back to Tk).
- **New layout:** `copos_sim_qt/` (`app.py`, `copos_bridge.py`,
  `copos_models.py`, `copos_style.py`, `tests/`), shared `suiteqt/`
  (byte-identical across the four desktop repos) + `suiteqt/tests/` (framework
  27, workflow UI 14, cross-app integration 4; CoPOS scenarios skip if sibling
  repos are absent). Data modules (`copos_sim_db.py`, `copos_sources.py`,
  `copos_codec.py`, `copos_xlsx.py`) are untouched; `copos_bridge.py` resolves
  sibling repos through `suiteqt.upstream`.
- **GUI feature wave:** item list uses ExtendedSelection (Ctrl/Shift-click)
  with multi-select **Delete** (one confirmation for the batch), right-click
  **Delete selected** / **Export selected as CSV…**, and
  `export_selected_items_to(path)`. Shared `suiteqt` now includes
  light/dark/system theme support, `InlineEditDelegate`/menu helpers and the
  shared Settings dialog (used by other suite apps). Tests:
  `copos_sim_qt` 39, `suiteqt` 51.
- **Workflow polish:** QSettings window state, item-search shortcuts +
  match count, Help→Keyboard shortcuts and Help→Health & diagnostics. Tests:
  `copos_sim_qt` 37, `suiteqt` 45.
- **Table UX + parity fixes:** Status pills (Active/Inactive/ready state),
  copy row/UPC + context menu, toasts, uniform Interactive headings, safe
  totals when a ring cart line's item was deleted (`removed` row). Tests:
  `copos_sim_qt` 35, `suiteqt` 40.
- **Parity:** complete desktop simulator parity (menus/aliases, register/tenders/
  returns/void/price check, items/categories/locations/inventory/pricing/
  reports/import/export/backup/counts/replace-text/constants/calculator/help,
  read-only App source guards, source switching). Default `copos-sim.db` and
  sibling `barcode-inventory/databases` paths preserved; CLI flags unchanged
  (`--db`, `--demo`, `--today`, `--app-db`, `--source`).
- **Tests (2026-12-24, all green):** `test_copos_sim.py` **44/44** (Xvfb);
  `copos_sim_qt/tests` **39/39**; `suiteqt/tests` **54/54** (offscreen, temp
  synthetic data, no network):
  `QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s copos_sim_qt/tests -q`
  and `… -s suiteqt/tests -q` (run with the PySide6 venv interpreter).
- **Remaining / next:** field sign-off then retire Tk escape hatch/modules;
  Linux `.deb` PySide6 runtime + data-root split; Windows PyInstaller onedir +
  per-user Inno Setup on Windows CI. Web behavior unchanged.

## Current state (2026-12-19)

**Clean adapter contract:** see [`../copos-bridge/docs/ADAPTER_CONTRACT.md`](../copos-bridge/docs/ADAPTER_CONTRACT.md) for layouts, current+legacy App-source field maps, synthetic fixture packs (`fixtures/pack-basic`, `fixtures/pack-edge`), and the local pre-write backup/ledger/restore contract (owned by `copos-bridge`).

- Working tree on `main`, docs current with a concise **Features** list in
  `README.md` and architecture/verification here.
- Tests (current 2026-12-21): `test_copos_sim.py` **42 tests pass** (all 42
  under `xvfb-run`; 6 GUI/display subtests skip headless). Companion
  `copos-bridge` **50 tests pass** (GUI skips headless) and integration test
  **1 pass**; sibling web suite in `spoilage-tracker/web` **89/89**.
- **Code audit (2026-12-19):** reviewed dynamic SQL (allowlisted columns),
  XLSX import/export, sorting, read-only source guards and CLI/GUI paths; no
  blocking defects found; tests re-run clean (42/42 with `xvfb-run`).

- **Second audit fixes (2026-12-19):** template `old_code` renames and `save_item` renames now move `sales_lines` and merge `counts` quantities; `export_movement_text` uses one grouped pass plus `sales_lines(item_code, sale_date)` and date indexes; `sales_since`/`sales_summary` exclude voided sales; file counts reject/report negative quantities; xlsx updates allocate a fresh Item Int# on collision; `backup_database` refuses the live database path; promotions/imports keep counts consistent. New tests cover rename reference migration, voided-sale summaries, negative counts, backup guard and indexes.
- **Web version (2026-12-19):** blue-screen simulator also runs in the
  `spoilage-tracker/web` Cloudflare Worker/D1 site at
  `https://spoiled-rotten.date/co-pos/sim/` (portal `/co-pos/`). Shared login
  cookie/roles; cloud `copos_*` D1 tables (`0010_copos.sql`, no seeded data) or
  read-only derived App view over the cloud inventory catalog. Browser-verified
  end-to-end on disposable D1: login, menus/prompt/Esc, items sort/search/CRUD,
  categories/locations, register sale with sale price + tax, reports, pricing
  editor, store constants, counts, exports, TXT/ITMCAT/XLSX imports and source
  switching. Web parity update (2026-12-28): reports movement/returns/missing-cost/on-sale, movement+TLOG exports, sale/location imports, merge items/categories, replace text, 8.9 price/sale processing, JSON backup download, disk usage, item count, department list, desktop-congruent menus/scope pages; movement/TLOG remain export/report outputs, JSON backup not SQLite, single tax rate, cloud D1. Web tests: `npm test`
  89/89 in `spoilage-tracker/web` (includes `tests/copos.test.mjs`, bridge
  target/multi-write and category/price-batch/workflow suites plus a synthetic
  `.xlsx` fixture); desktop simulator tests 42. Current production Worker
  `0dd55c71-466a-4fc3-9e29-f1ba93097879`, shell cache
  `spoiled-rotten-shell-v46`. See `spoilage-tracker/web/README.md` → "CoPOS area".
- CoPOS 4.1 `.xlsx` Item Database spreadsheet import is supported (`copos_xlsx.py`
  + `CoPOSSim.import_items_xlsx`, auto-detected by `import_file`, CLI `import`
  and GUI 10.6.1). The local default `copos-sim.db` was rebuilt from
  `databasedec2026.xlsx` (Dec 15 2026 export): **18,511 items, 148 categories,
  5.9 MB**, imported in ~5.2 s; the demo DB (18 items) is preserved at
  `backups/copos-sim-demo-before-dec2026.db`. Raw `.xlsx`/`.db` files are
  git-ignored.
- App database mode reads both current barcode-inventory schema
- Read-only lookup fallback for barcode-inventory desktop **Populate from CoPOS…** is served from `copos-sim.db` through `../copos-bridge/translator.py` `lookup_copos_items` (SQLite `mode=ro`; code + alt_code matches, plus PLU suffix cross-check for 5+ leading-zero UPCs, no writes; covered by `test_copos_bridge.TestCoposLookupReadOnly`). The cloud web lookup uses `copos-tracker-db` `/api/copos/bridge/lookup` instead; live Worker `8edeae1f-91ce-469e-a2e0-4b45f20a9e5c`, shell v55, web 122/122.
  (`vendor`/`srp`/`cost`/`shelf_stock`/`back_stock`) and legacy rows
  (`manufacturer`/`lowest_price`/`highest_price`). Unit SRP uses positive
  `srp` else the legacy price pair; Unit Cost uses local `cost` when present.
- Production barcode-inventory schema migration `0008_product_fields.sql` is
  applied; local real-catalog view reports 1,197 items / 1,200 products across
  7 databases and 38 categories.

## Architecture

```
sim_app.py (Tk blue-screen GUI) ──┐
                                  ├─► active source (self.db)
copos_sim_cli.py (argparse CLI) ──┘     ├─ CoPOSSim (copos_sim_db.py, read/write)
test_copos_sim.py (unittest) ─────       │      ├ copos_codec.py (TSV/TLOG codecs)
                                         │      └ copos_xlsx.py (CoPOS 4.1 XLSX reader)
                                         └─ AppCatalogSource (copos_sources.py, read-only)
                                                └ bridge defaults to copos-sim.db or barcode-inventory databases/*.db
```

- **Model first**: all logic lives in `copos_sim_db.py` and `copos_sources.py`;
  GUI/CLI are thin layers. Source objects expose the same read/export/report
  methods (`item_count`, `category_count`, `list_items(search, limit)`,
  `find_item`, `get_item`, `list_categories`, `category_int`,
  `counts_summary`, `sales_summary`, `latest_sale_date`, `get_meta`,
  `active_sale_price`, `export_items_text`, `export_categories_text`,
  `export_pricing_text`, `export_movement_text`, `export_counts_text`,
  `export_tlog_text`, report methods). `AppCatalogSource` raises
  `SourceUnavailable` for write methods; CLI/GUI also guard via `read_only`.
- **DB tables** (`CoPOSSim.__init__`): `items` (code PK + all 74 template keys
  except code/old_code + created_at/updated_at), `categories` (+ category_int),
  `locations`, `sales_headers` (txn_type S/R, ISO sale_date, txn_no,
  register_no, cashier/member, gross/discount/total/tax/net, items_count, cogs,
  gross_profit, void_flag, tender, sale_time, return_method), `sales_lines`
  (unique txn_type+sale_date+txn_no+line_no+register_no), `counts`
  (month+code snapshot), `meta` (store_name, tax_rate 7.0,
  member_discount_rate 10.0, next_category_int), `import_log`.
- **Lookup** (`find_item`): exact code → alt_code → PLU dot/zero-pad variants →
  canonical GTIN equivalence; inactive hidden unless `include_inactive=True`.
  App source: exact → canonical (14-digit zfill / PLU canonical) → PLU variants.
- **Import semantics**: blank template cells never erase existing values; new
  items get defaults; `old_code` renames with collision check; categories code
  ≤8/desc ≤30; pricing matches exact then canonical; sale file matches code or
  vendor SKU; counts set absolute QOH + snapshot.
- **CoPOS 4.1 Item Database XLSX import** (`copos_xlsx.py` +
  `import_items_xlsx`): single sheet, preamble rows (Source/Created On)
  collected and skipped, header row auto-detected by `UPC/PLU` + `Description`,
  77 headers mapped via normalized alias table (`HEADER_MAP`: 74 item keys
  incl. legacy template labels plus extras `WIC Status`, `Country of Origin`,
  `Inactive`; unknown columns reported as `ignored_headers`). Rows stream via
  `ET.iterparse` from the sheet XML + shared strings; import is one transaction.
  `import_file` dispatches `.xlsx`/`.xlsm` to `import_items_xlsx` (catches
  bad zip/header → `{"kind":"xlsx_items","error":...}`), refuses legacy `.xls`;
  `detect_kind` returns `xlsx_items`/`xls_items` by extension. Full-snapshot
  semantics: blanks stored as `""`/NULL (unlike template imports). Normalization:
  leading `'` stripped only for code/vendor_sku/alt_code/location (product
  names like `'NDUJA` keep it); Excel serials (1900 system, 20000..90000) in
  date columns → ISO via `excel_date_to_iso`; whitespace collapsed/trimmed;
  `Inactive` only fallback for blank `Active`. Dirty values preserved:
  `taxable` `Y1/Y2/Y3` (also handled by `_coerce_item` via `Y\d+` and
  `flag_yes()` in register/return/GUI tax), `random_weight` `UNFI`, blank
  shelf tags; blank QOH stays NULL. Item Int# preserved when unused, otherwise
  next available; duplicate workbook codes skipped with error. Non-empty
  `Item Category Code` values created in `categories` if absent (description
  blank — the item export carries no category descriptions). Re-import updates
  existing rows, adds 0. Real Dec-2026 export: 18,511 parsed/added, 148
  categories, 0 skipped/errors, ~5.2 s; item_int preserved 1..18767; categories
  descriptions blank; extra columns all blank.
- **Large dataset import**: `import_items_text` now computes
  `next_int = self._next_item_int()` once and increments per inserted item
  (previously called`_next_item_int()` per row = quadratic). Measured 5,000
  rows: text 700 KB → import **0.59 s**, export 0.82 s. Import is a single
  transaction (one commit at end). GUI `refresh_items`/`refresh_inventory`
  render at most `MAX_TABLE_ROWS = 3000` rows with a `(showing first N)` note;
  CLI `list-items --limit N`.
- **AppCatalogSource details** (`copos_sources.py`):
  - discovers top-level `*.db` in the databases dir, honors `order.json`
    labels like barcode-inventory, display labels = first letter upper.
  - reads only `products` columns present; skips DBs with missing table/upc
    and records `error` in `databases`.
  - dedupe per canonical key: prefers qty > 0, then usable price, then title,
    then earlier DB order (same preference as bridge export); `source_db`
    keeps the winning aisle; `source_duplicates` count.
  - categories derived: sorted distinct `category` names → unique uppercase
    ≤8 codes; descriptions title-cased ≤30; Produce/Bulk/Meat/Seafood/Deli/
    Bakery/Floral get random_weight Y + LBS.
  - brand: `brand_display` raw, `brand_code` ≤6 alnum uppercase; unit_srp =
    positive `srp` else first positive of lowest_price then highest_price;
    unit_cost = `cost` when present (both schemas read; vendor falls back to
    manufacturer); department "1"; qty from quantity_on_hand; active Y;
    food/EBT/discountable Y, taxable N; created_at ISO date; item_int
    sequential from 1001.
  - exports: items template (preamble+74 header), categories, pricing (rows
    with price; cost blank), counts, movement (header-only with blank costs and
    zero sold windows); TLOG raises `SourceUnavailable` (no sales tables).
  - report methods: valuation/status actual from items; sales reports return an
    explanatory "APP DATABASE (READ-ONLY) — no sales transactions" text;
    missing cost / on-sale reports explain when rows lack local `cost` or
    barcode-inventory has no sale columns (current-schema `cost` is read).
  - `reload()` re-reads disk (called on every switch to app mode, so external
    app changes are picked up).
- **GUI authentic blue-screen clone** (`sim_app.py`):
  - palette: BG `#0000A8`, FG `#FFFFFF`, FG_DIM `#B4CCFF`, INPUT_BG `#00AAAA`
    / INPUT_FG `#000000`, BAR_BG `#C0C0C0` / BAR_FG `#000000`, SELECT_BG
    `#AA0000` / SELECT_FG `#FFFFFF`, WARN `#FFFF66`, RED `#FF5555`,
    GREEN `#66FF99`; monospace font (DejaVu Sans Mono/Menlo/Liberation/Courier).
  - header: 3 columns (`v4.4`/time/`[Rel]` left; `<<<< CoPOS - Main Menu >>>>`
    /`[F10] for Help`/phone center; `Station: 104`/`Job =>: 5`/date right on
    main menu; sub-screens `[4.1]` / `>>> Title <<<` / date+time).
  - SOURCE bar with toggle buttons + metadata (CoPOS DB path/items/cats/build
    or APP DATABASE READ-ONLY summary + relative path).
  - main menu numbered list `*1)`…`*11)` + ` 12) LOG OUT`, clickable lines,
    and `Select the desired Option By Number:` cyan prompt entry. Menu paths
    typed at prompt (`0`/`1`/`1.1`, `4.1`, `4.2`, `4.6`, `6.1.2`, `8.1`,
    `10.6.1`, `10.6.2`, `11`, `12`…) dispatch via `execute_menu_command`.
  - submenus use `_render_options` (clickable numbered options + same prompt);
    option dispatch replaced per menu.
  - bottom `You Can:` light-gray choice bar (`_set_bar`), first/default action
    red; disabled state in app mode for mutating actions.
  - **clickable heading sorting** on all four Treeview tables (Items,
    Categories, Inventory, Locations): `_make_tree(..., sort_handler=...)`
    installs Tk heading callbacks; `_toggle_sort(table, col)` = ascending on
    first click/new column, descending on repeat; `_update_sort_headings`
    rewrites heading text with ▲/▼ (base labels on `tree._sort_labels`);
    `_sort_rows(rows, key_map, state)` sorts the full filtered row list
    (numeric-aware via `_sort_cell_value`, case-insensitive text, blanks
    appended last in both directions) BEFORE slicing to `MAX_TABLE_ROWS`;
    sort state lives in `self._sort_states` and persists across refresh,
    search and source switches. Inventory now loads all rows via
    `list_items()` and slices after sorting (was DB-limited to 3000).
  - screens: `show_main_menu`, `show_database_menu`, `show_items`,
    `show_item_editor`, `show_merge_items`, `show_categories`,
    `show_category_editor`, `show_merge_categories`, `show_locations`,
    `show_inventory` (+ 6.1.2 count entry), `show_inventory_menu`,
    `show_pricing`, `show_pricing_menu`, `show_price_editor`
    (`load_price_item`, `calc_srp_from_margin`, `calc_margin_from_price`,
    `save_price_form`), `show_replace_text`, `show_import`, `show_export`,
    `show_reports`/`generate_report`, `show_system_menu`, `show_constants`,
    `backup_database`, `show_disk_usage`, `show_item_count_info`,
    `show_other_menu`, `show_calculator`, `show_departments`, `show_help`,
    `show_scope`; register `ring_item`, `tender_sale`, `tender_return`,
    `void_last`, `price_check`, `clear_sale`.
  - source switching: `switch_source("copos"|"app")` loads/reloads app source,
    clears cart, calls `refresh_store_label()`, re-renders current screen
    via `_rerender_current()` (mapping includes menu/register/items/editors/
    categories/locations/inventory/pricing/reports/constants/calculator/
    replace_text/help), catches FileNotFoundError/OSError/ValueError leaving
    mode unchanged and showing `APP DATABASE UNAVAILABLE`; status overrides to
    READ-ONLY message in app mode.
  - `_render_options` binds both `<Return>` and `<KP_Enter>` (numeric-keypad
    Enter, X11 keysym `KP_Enter`) to submit; the same helper `_bind_enter()` is
    used on register code/qty entries, items search, count code/qty entry,
    price item-code lookup and calculator fields.
  - **Esc = back**: `self.bind_all("<Escape>", self._on_escape)` → `go_back()`
    uses `_parent_action()` mapping screen → parent: submenus/register/reports/
    help → main; items/categories/item & category editors → their parents;
    locations/inventory/replace_text → inventory menu; pricing/price_editor →
    pricing menu; import/export/calculator → other menu; constants → system
    menu; scope pages return to `self._scope_back` (set by `show_scope`, reset
    by `show_help`). On main menu Esc only sets a status hint. The handler
    returns `"break"`.
  - read-only guards: `_writable(action)` used by all mutating methods; app
    mode also disables buttons in choice bars (state disabled) and shows
    yellow warnings; `is_readonly()` exposes state. `price_check`, exports
    (except TLOG), reports, item/category/inventory viewing, search work
    read-only.

## Verification status

- `xvfb-run -a -s "-screen 0 1280x800x24" python3 -W error::ResourceWarning -m unittest
  `test_copos_sim -v` → **42 tests pass** (all 42 under `xvfb-run`; 6
  display/GUI subtests skip headless):
  - codec/TLOG/detection, dirty seed, lookups, sales math/window/returns/
    errors, imports/exports/movement, CLI flow (existing)
  - **XlsxImportTests**: synthetic CoPOS-style workbook writer (77 real headers
    + Mystery Column), shared strings/numeric cells; header map covers all item
    keys + extras; parse/prep/import; apostrophe rules; Excel serial dates;
    blank QOH/shelf-tags; dirty taxable Y1/Y2/Y3 + UNFI random_weight; Inactive
    fallback; categories created blank; item_int preserved/next; register tax
    for Y2/Y3; export preserves Y2; idempotent re-import; broken/legacy files;
    bad-header rejection; CLI import/detect/list/summary; GUI import log/items/
    categories/inventory/price-editor — 4 tests
  - AppCatalogSource mapping/dedupe/search/counts/reload/read-only guards/
    exports/reports (new), including current-schema `vendor`/`srp`/`cost`
    fields with legacy fallback
  - EditingAndReportTests: item CRUD + `.PLU` + merge/delete guards/rename +
    replace text/category CRUD/merge/locations/periodic count; pricing helpers/
    reports/backup/void; 4,000-row linear import < 10 s (new)
  - CLI app source list/show/categories/summary/export/tlog-refusal/write
    refusal/missing dir/sources/report (new)
  - GUI old register/screens flow + new dual-source switch/read-only test +
    menu prompt paths/CRUD forms/merge/price editor/reports/constants/backup/
    calculator/register extras + **Esc back navigation & KP_Enter submission**
    + **clickable heading sorting** (invokes real Tk heading `command` via
    `tree.tk.call(tree.heading(col, "command"))`; Items description/cost
    text+numeric with blanks last, categories description/margin, inventory
    QOH, locations code; asc→desc arrows; search preserves sort; 3,505-row fake
    list asserts sorting before 3,000-row cap and count label)
    (new)
- Bridge regression: `../copos-bridge` **50 tests pass**, integration test
  `test_integration_copos_sim` **1 test passes** with this repo.
- Screenshots under Xvfb inspected with vision: main menu, item database,
  register sale, item editor, app-mode items (read-only banner + Source DB
  column visible), reports. Real imported data verified in GUI: Items shows
  `18511 item(s) found (showing first 3000) / 18511 total`, source metadata
  `items: 18511 · categories: 148`, real rows (`0 21/25 FROZEN SHRIMP`,
  negative QOH red); render ~0.9 s. File Import screen buttons were retuned to
  a 2-column × 3-row grid after a 6th button clipped off-screen (verified all
  six fully visible). Register on imported item `0` works ($18.99 + 7% tax =
  $20.32; `Y2` taxable). Layout: no clipped/overlapping widgets; blue/white
  palette matches public CoPOS screenshots; `X` in captures is X cursor. Item
  editor two-column form fits comfortably. Minor visual tradeoff: source bar
  metadata may truncate very long app paths (shortened with relative path +
  `…` trim); table cells truncate long descriptions/brands as designed;
  `ReadOnly` item footer was updated to avoid "double-click to edit" wording.

## Pitfalls / lessons

- **Keyboard**: `_bind_enter(widget, callback)` must bind BOTH `<Return>` and
  `<KP_Enter>`; a plain `<Return>` binding ignores numeric-keypad Enter on X11.
  Esc is a global `bind_all("<Escape>")` handler (`_on_escape` → `go_back`)
  and returns `"break"`; when adding a new screen, add its parent to
  `_parent_action()` (and set `_scope_back` if using `show_scope`). Do not bind
  Esc on individual entries or it may stop working when focus changes.
- **`_set_bar` already wraps labels in `[ ]`** — pass `"Add"` not `"[Add]"` or
  you get `[[Add]]`.
- **`_entry` keyword collision**: helper must `kw.pop("font", ...)` or callers
  passing `font=` raise `TypeError: got multiple values for keyword argument`.
- **`refresh_items(search=None)` keeps the previous search box text**; pass
  `""` to clear (tests do).
- **App source default dir is NOT loaded at startup** unless `source="app"` or
  `switch_source("app")`; missing dir handled gracefully. `AppCatalogSource`
  opens DBs with SQLite URI `mode=ro` and closes connections immediately.
- **GUI dual mode guard test**: `ring_item` in app mode must return None and
  leave status containing READ-ONLY; `save_item_form` similarly; `do_export`
  returns `{"kind", "error"}` for TLOG in app mode rather than raising.
- **Item edit requires `original_code`**: `save_item(data, original_code=...)`
  treats code collision as duplicate-add error unless editing that same code;
  explicit form edit clears supplied blank fields; template imports leave blanks
  alone.
- **`.PLU` numbering**: `next_plu()` starts at 1001 and treats both `1002` and
  `.1001` as used 4-digit PLUs; deleting `1002` frees it again.
- **Delete vs merge**: items with rows in `sales_lines` cannot be deleted
  (raise ValueError); `merge_items(src, tgt)` moves sales lines (updating
  item_code/item_int/dept/category), combines counts, then deletes source.
  Renaming an item updates `sales_lines.item_code` and counts.
- **Periodic count sets QOH to counted qty** (absolute) and snapshots month;
  real CoPOS periodic figures use a separate valuation step (documented
  simplification).
- **Large import**: only `_next_item_int()` per row was quadratic; fixed by
  caching. Keep batch imports in one transaction; don't add per-row commits.
  GUI caps table render at 3000 rows (`MAX_TABLE_ROWS`).
- **XLSX import pitfalls**: Excel serial dates use the 1900 system epoch
  `1899-12-30` (guard range 20000..90000 so code-like numbers aren't mistaken
  for dates; date columns are explicit in `DATE_ITEM_FIELDS`). Strip leading
  apostrophes ONLY on code-like fields — descriptions legitimately start with
  apostrophe (`'NDUJA`). Do not run XLSX rows through `_coerce_item()`-based
  template import: blanks must be applied (snapshot) and dirty flags preserved;
  `import_items_xlsx` writes typed raw values directly. `Taxable` values
  Y1/Y2/Y3 are preserved raw; any flag starting with Y is treated as taxable
  (`flag_yes`), and `_coerce_item` preserves `Y\d+` so editing/saving an
  imported item doesn't wipe its tax class. `Random Wt` values like `UNFI` and
  blank `Shelf Tags` / NULL `QOH` are deliberate; do not default them. Item
  Int# may exceed visible item count (gaps from deleted items) — preserve it
  and compute next via MAX; update existing keeps imported int. Categories in
  the item export have codes only (descriptions blank). Extra 2026 columns
  WIC Status/Country of Origin are ignored/reported (blank in data). Raw `.xlsx`
  exports are git-ignored; tests generate a synthetic workbook with
  `build_copos_xlsx()` rather than committing real store data. When adding GUI
  import buttons keep them in a grid — six in one row clipped `Auto-detect`.
- **App report methods must always exist** on both sources (GUI report screen
  calls them in app mode and expects explanatory text for sales reports).
- **Table sorting**: heading clicks are wired through `_make_tree`'s
  `sort_handler`; a test can trigger the real callback with
  `tree.tk.call(tree.heading(col, "command"))`. Never sort only the rows
  currently inserted in the Treeview — `refresh_items`/`refresh_inventory`
  sort the full filtered result first and then slice `MAX_TABLE_ROWS`.
  Blank cells (`None`/empty) stay last for both directions by appending them
  after the reversed non-blank sort. Sort state is per table in
  `_sort_states` and should persist across Search/Refresh and source switches;
  reset only when you intentionally want a new default order. Inventory
  sorting fetches the whole item list (~1.1 s on 18.5k rows, including screen
  render) instead of passing `limit=MAX_TABLE_ROWS` to the DB. Arrow markers
  (▲/▼) are added by `_update_sort_headings` using each tree's `_sort_labels`;
  base heading text must not include arrows.
- **App source `get_meta`/`active_sale_price`** are shims so register price
  check and constants display don't crash in read-only mode.
- **GUI tests**: use `xvfb-run`; close every app with `_on_close()` (closes
  SQLite; ResourceWarning otherwise). Don't call `app._pump` — helper is on the
  test class (`self._pump(app)`).
- **Existing seed overlap**: dirty demo shares GTINs with bridge fixture
  (`012000161001`, `400123456…`, `.1001`); integration asserts added=4
  updated=3 / 22 items — keep seed codes stable.

## How to extend

1. **New CoPOS file layout / import**: add columns+parser/writer to
   `copos_codec.py` (mirror in `copos-bridge/copos_formats.py` if bridge must
   read it), `detect_kind` rule, `import_file` branch, CLI/GUI wiring; add both
   CoPOSSim and AppCatalogSource exports if applicable.
2. **More CoPOS screens**: follow the pattern of `_render_options` for
   menu paths, `_set_header`/`_set_bar`; keep the menu number labels faithful
   to the manual; add dispatch keys under the parent menu and main menu.
3. **Real CoPOS periodic inventory / floating-fixed margin**: extend
   `record_count`/price editor with fixed-field semantics; add tests.
4. **TLOG replay / more register realism**: parser exists
   (`copos_codec.parse_tlog_text`); split tender, EBT, discounts, void/rerun
   fields already in TLOG dicts. Sales currently don't decrement QOH by design.
5. **App source labels/aisle filter**: `AppCatalogSource(label=...)` or filter
   by source DB could be added; dedupe preference intentionally matches bridge.
6. **Membership / IOU / special orders**: would need new tables/UI; out of
   current clean-room scope.
