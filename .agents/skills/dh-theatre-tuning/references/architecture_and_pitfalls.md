# Theatre Tuning Architecture, Memory Addresses & Pitfalls

Reference companion to [SKILL.md](../SKILL.md). Derived from the `E3mapToDHFull` Spanish Civil War (`SCW`) tuning pipeline (`Darkest Hour v1.05.2`, 32-bit x86).

---

## 1. Engine Memory Addresses (`Darkest Hour v1.05.2`)

Defined in [dh_calibrate.py](../scripts/dh_calibrate.py):

| Symbol | Address | Type / Notes |
| --- | --- | --- |
| `ADDR_GAMESTATE_PTR` | `0x00893530` | Pointer to game state struct; date is at `+0x14` (6 bytes: `hour, day, month, flags, year_lo, year_hi`). |
| `ADDR_UI_CLOCK_STR` | `0x00D0B68C` | Formatted UI clock buffer (`H:00 Month D, Y`). |
| `ADDR_MAPMODE` | `0x00A98440` | Current mapmode (`0` = political, `3` = diplomatic). |
| `ADDR_MAP_PTR` | `0x00A98460` | Map view struct pointer. |
| `ADDR_MAP_ZOOM` | `0x00A98464` | Current zoom level (`0` = closest useful theatre view). |
| `ADDR_MAP_X` | `0x00A98468` | Camera world X coordinate (writable for exact centering). |
| `ADDR_MAP_Y` | `0x00A9846C` | Camera world Y coordinate (writable for exact centering). |

---

## 2. DirectDraw Windowed UI Automation & Screenshots

- **DPI Awareness:** Call `SetProcessDpiAwarenessContext(PER_MONITOR_AWARE_V2)` (fallback: `SetProcessDPIAware()`) before querying window rects or sending mouse input.
- **Coordinate System:** Store **client-area relative** coordinates in `ui_coords.json` and resolve them at runtime with `ClientToScreen()`. Never hardcode absolute desktop pixels if window borders/titlebars may shift.
- **Input Method:** Use Win32 `SendInput` with `MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK` for clicks/parks. Use `Enter` to dismiss scenario briefing popups (their button Y shifts with text length).
- **Screenshots:** Native `F11` produces garbled output in windowed mode. Use `PIL.ImageGrab` on the visible client rect. DirectDraw cannot be reliably captured when occluded or headless, so the user should not obscure the game window during active runs.
- **Clean Framing:**
  1. Write `camera_theatre` (`[x, y]`) directly to `ADDR_MAP_X`/`ADDR_MAP_Y`.
  2. Click one belligerent province so Diplomatic mode (`mapmode = 3`) highlights opposing alliances in green vs red.
  3. Click the bottom-left ledger collapse triangle (`close_ledger_click`) so scrolling log text does not obscure the map.
  4. Move the cursor to `cursor_park` (away from window borders to prevent edge-scrolling and off heavy stacks to hide tooltips).
- **Save-file camera fields ignored:** `mouse = { ... }` and `map = { ... }` inside `.eug` saves are ignored on scenario load; the engine centers on the selected country's capital (`U57` Andorra). Memory-writing `ADDR_MAP_X`/`ADDR_MAP_Y` is the reliable fix.

---

## 3. Speed Hacks & Runtime Management

- **Process priority:** Launch/set DH to `HIGH_PRIORITY_CLASS` (`0x80`).
- **Ocean camera parking:** Between monthly captures, move `ADDR_MAP_X`/`ADDR_MAP_Y` to open ocean (`[10000, 5500]`) so DirectDraw skips rendering armies/borders every frame. Measured speedup on SCW: `34.3s -> 28.6s` per month (`~17%` faster). Pass `--no-ocean-park` only when visually debugging live.
- **Game speed:** `set_gamespeed = 7` in `scenarios/<THEATRE>.eug`.
- **HDD cold-cache variance:** First load after boot or disk pressure can take `60-120s`; keep `main_menu_timeout_sec` and `scenario_load_timeout_sec` at `>= 150.0`.
- **Unrelated wars:** Disabling distant wars (e.g., Japan-China during SCW runs) in the test `.eug` can save 1-2 minutes per run without affecting the target theatre.
- **Pause control:** `Scroll Lock` (`VK_SCROLL = 0x91`): **ON** = proceed, **OFF** = pause requested. File fallback: create `<work-dir>/PAUSE`.
- **Multi-instance warning:** DH allows multiple processes, but they overwrite the same `scenarios/save games/` and `savedebug.txt` unless run from separate folder copies. Also check for leftover hung `Darkest Hour.exe` processes before launching.

---

## 4. Self-Contained Skill Inventory

Everything required to run a new theatre benchmark lives inside `.agents/skills/dh-theatre-tuning/`:

| File | Role |
| --- | --- |
| [scripts/dh_calibrate.py](../scripts/dh_calibrate.py) | DirectDraw-safe Win32 launcher, DPI/SendInput helper, `ImageGrab` capture with optional grid, read-only memory probe, camera writer, cold-start `verify-flow`. Auto-discovers mod root. |
| [scripts/dh_runner.py](../scripts/dh_runner.py) | Config-driven batch orchestrator (`--run-id`, `--theatre-config`, `--ui-config`, `--work-dir`, `--runs`, `--max-year`, `--max-month`, `--early-abort`, `--no-ocean-park`, `--no-midmonth`, `--no-scroll-lock`). Archives saves, STEM CSVs, screenshots, logs, `theatre_config.json`, and git diff hash. |
| [scripts/dh_analyze.py](../scripts/dh_analyze.py) | Config-driven savegame/graph parser, STEM telemetry reader, generalized 100-point historical scorecard, churn/transit-time stats (`save`, `run`, `compare`). |
| [scripts/dh_map.py](../scripts/dh_map.py) | Config-driven programmatic theatre map renderer and Diplomatic/Programmatic timeline contact-sheet builder (`save`, `run`). |
| [examples/scw_theatre.json](../examples/scw_theatre.json) | Complete reference theatre config for the Spanish Civil War (`NAT` vs `REP`, `N-S` corridor, North & Catalonia pockets, key events, `SwitchAI` filters, map bbox & crop). |
| [examples/ui_coords_1910x1012.json](../examples/ui_coords_1910x1012.json) | Calibrated `1910x1012` client-area coordinate template (`scenario_entry`, `observer_flag`, `camera_theatre`, `camera_ocean`). |

For binary engine patches (separate from data/AI tuning), create temporary per-patch mini-test scenario builders and runners inside your `<theatre>_tuning/` folder rather than hardcoding them into this skill.

---

## 5. Encoding, DHFScript & Mod-Specific Pitfalls

1. **Encoding separation (`UTF-8` vs `Latin-1`):**
   - **Agent & skill files** (`AGENTS.md`, `.agents/skills/**`, `.py`, `.json`) MUST be saved in **`UTF-8`** so the agent harness loads them cleanly.
   - **Darkest Hour mod data files** (`.txt`, `.ai`, `.csv`, `.eug`) MUST be saved in **`Latin-1` (`cp1252`)** via raw binary Python (`open(..., 'rb')` -> `.decode('latin-1')` -> exact single-match replace -> `.encode('latin-1')`), asserting unchanged pre-existing non-ASCII byte counts and `brace_diff == 0`.
2. **0-indexed months in event triggers:** `month = 0` is January, `month = 1` is February, `month = 3` is April, `month = 11` is December.
3. **`persistent = yes` events:** Do **not** appear in savegame `history = { ... }`! Track whether they fired via the global/local flag they set (e.g., `sprSouth` for `2401606`).
4. **Unit `toughness` / `defensiveness`:** Since DH 1.04+, higher values mean *worse* combat performance (renamed in UI to "offensive/defensive vulnerability").
5. **Global unit changes caution:** `militia` and other unit types are heavily used outside Spain (e.g., USSR/UK light infantry, LDV/Home Guard). Compare `E3` against `Darkest Hour Full` and `TRP_106_mp_client` before touching `db/units/`.
6. **`garrison.area_multiplier` default:** Any area omitted from `area_multiplier` defaults to **`1.0`**. If an AI leaves regular infantry on low-value islands/colonies (e.g., Canaries `963`), add an explicit low cap (e.g., `963 = 0.3`).
7. **`min_mission_strength_org` vs `policy_effects.csv`:** The engine compares `min_mission_strength_org` (e.g., `0.7`) against the unit's **effective** max org (after `freedom` / `interventionism` `MODIFIER_ORG`), *not* raw `max_organisation`. If AI interceptors stay grounded, check mission assignments for neutral airspace or empty sea zones (`FUN_004a4c10`).
8. **Duplicate/backup AI switch events:** Verify in `SwitchAI.txt` which events actually fire at runtime (for example, `SPA.ai`/`SPR.ai` load at `initialSetup` `id = 100`, while `2401600`/`2401601` are backups).
9. **Savegame history parsing:** Search from the *last* `\nhistory = {` block in `.eug` saves to avoid matching unrelated `history` keys earlier in the file.
10. **Verify live mechanics before tuning `misc.txt`:** Global constants (`Min inflicted ORG damage`, `Breakthrough`/`Encirclement` multipliers, moving org regain) affect `Fall Gelb` and `Barbarossa`; measure combat event frequency and test in isolation first.
