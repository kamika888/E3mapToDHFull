---
name: dh-theatre-tuning
description: >-
  End-to-end workflow for automated AI-vs-AI historical tuning of any Darkest Hour
  theatre or campaign in E3mapToDHFull: converting a save into a hands-off test
  scenario, calibrating DirectDraw UI automation, running multi-iteration batches
  with Scroll Lock pause control, scoring monthly saves/screenshots, and iterating
  safely on AI/event files or engine patches. Use whenever setting up or running
  automated theatre playthrough benchmarks (e.g., Fall Gelb, Barbarossa, China, SCW).
---

# Darkest Hour Automated Theatre Tuning

Self-contained, config-driven runbook for configuring, running, scoring, and iterating on AI-vs-AI historical campaigns in `E3mapToDHFull`. All helper scripts and example configs live inside this skill folder and do not depend on temporary `*_tuning/` directories.

- Scripts: [dh_calibrate.py](./scripts/dh_calibrate.py), [dh_runner.py](./scripts/dh_runner.py), [dh_analyze.py](./scripts/dh_analyze.py), [dh_map.py](./scripts/dh_map.py)
- Example configs: [scw_theatre.json](./examples/scw_theatre.json), [ui_coords_1910x1012.json](./examples/ui_coords_1910x1012.json)
- Reference: [Architecture, Memory Addresses & Pitfalls](./references/architecture_and_pitfalls.md)

## Core Principles

- **Statistical discipline:** Never judge a change from 1 run. Use `3` runs for fast early-phase diagnostics and `5` runs for full-campaign validation.
- **Minimal AI-vs-player divergence:** Avoid artificial AI handicaps or theatre-only passivity. Ask: *"Would a human player do this?"* Prefer fixing underlying bugs, logistics/TC bottlenecks, garrison priorities, or symmetric triggers first.
- **Fast feedback loops:** Run short diagnostic windows (e.g., first 12 months) before committing to full multi-year batches (`~8 min/game-year`).
- **Encoding separation:**
  - **Mod data files** (`.txt`, `.ai`, `.csv`, `.eug`) MUST be saved in **`Latin-1` (`cp1252`)** with balanced braces (`{` == `}`).
  - **Agent & skill files** (`AGENTS.md`, `.agents/skills/**`, Python scripts, JSON configs) MUST be saved in **`UTF-8`**.
- **Safety:** Never run `git commit` or `git push` automatically.

---

## Phase 1: Workspace & Theatre Config Setup

1. Create a temporary, gitignored working folder `<theatre>_tuning/` at the mod root (add `<theatre>_tuning/` to `.gitignore`). `dh_runner.py` creates `runs/<run_id>/{saves,stem,screens,maps,logs}` automatically.
2. Copy [scw_theatre.json](./examples/scw_theatre.json) to `<theatre>_tuning/theatre.json` and customize:
   - `name`, `display_name`, `observer_name` (e.g., `"Andorra"`), `observer_tag` (`"U57"`)
   - `start_ym`, `active_start_ym`, `midmonth_window`
   - `regions` / `areas` / `extra_provinces` (matched against `map/Map_3/Province.csv`)
   - `side_a` & `side_b`: `key`, `primary_tag`, `tags`, `colors`, `cores` (key strongholds)
   - `corridors`: BFS land-link checks (`from_prov`, `to_provs`, `ideal_by_ym`, `ok_by_ym`)
   - `pockets`: ordered province lists (`fall_window`, optional `check_order` and `link_from_prov`/`link_to_provs`)
   - `island_or_offmap_provs`, `key_events`, `switch_ai` filter tokens, `war_end` target winner & timing windows, `map` (`bbox`, `city_labels`, `diplo_crop_bbox`)
3. Keep `PLAN.md` and `<theatre>_tuning_log.md` inside `<theatre>_tuning/` to track hypotheses, batch scores, and edits.

---

## Phase 2: Convert a Starting Save into a Hands-Off Scenario

1. Copy the desired starting save (taken right after any randomizing setup events, if reproducibility matters) to `scenarios/<THEATRE>.eug` (and companion `scenarios/<THEATRE>.eug.cfg`).
2. Update the `header` block:
   - `name = "<THEATRE>"`
   - `optionfile = "scenarios\<THEATRE>.eug.cfg"`
   - `saved = yes`
   - `set_gamespeed = 7` (maximum speed)
   - `selectable = { U57 <TAG1> <TAG2> }` — always include `U57` (Andorra) for hands-off observer play.
3. In the interface section, set Diplomatic mapmode at close zoom for clear red/green territory screenshots:
   - `mapmode = 3`
   - `zoom = 0`
4. Optional performance tweaks (document in `PLAN.md`):
   - Confirm `SwitchAI.txt` logging is enabled in `db/misc.txt` if tracking AI switch dates (`dh_runner.py` flushes stale `SwitchAI.txt` automatically before each run).
   - Optionally disable completely unrelated wars in the test `.eug` to shave 1-2 minutes per run.

---

## Phase 3: Calibrate UI & Camera (`ui_coords.json`)

Copy [ui_coords_1910x1012.json](./examples/ui_coords_1910x1012.json) to `<theatre>_tuning/ui_coords.json`, then calibrate once per display resolution using [dh_calibrate.py](./scripts/dh_calibrate.py):

1. Launch DH and capture the main menu with coordinate grid:
   ```powershell
   python .agents/skills/dh-theatre-tuning/scripts/dh_calibrate.py --work-dir <theatre>_tuning launch --capture 01_main_menu
   ```
2. Record client-area relative coordinates (resolved via `ClientToScreen()`) in `<theatre>_tuning/ui_coords.json`:
   - `main_menu.single_player`
   - `scenario_screen.scenario_entry`, `observer_flag`, `start_button`
   - `briefing.use_enter = true` (more reliable than clicking dynamic popup buttons)
   - `ingame.camera_theatre` (world coordinates written directly to `ADDR_MAP_X`/`ADDR_MAP_Y`)
   - `ingame.camera_ocean = [10000, 5500]` (for faster rendering between captures)
   - `ingame.select_province_click` (one province belonging to a belligerent so Diplomatic mode paints clear alliance colors)
   - `ingame.close_ledger_click` (bottom-left triangle that collapses the ledger overlay)
   - `ingame.cursor_park` (safe spot away from screen edges so tooltips and edge-scrolling do not trigger)
3. **Validation (cold-start verify):**
   ```powershell
   python .agents/skills/dh-theatre-tuning/scripts/dh_calibrate.py --work-dir <theatre>_tuning verify-flow --config <theatre>_tuning/ui_coords.json
   ```
   Confirm `verify_04_theatre_framed.png` shows the target theatre framed cleanly in Diplomatic `zoom=0`, ledger collapsed, and clock advancing.

---

## Phase 4: Run Automated Batches (`dh_runner.py`)

Before launching a multi-run batch:
- **Check no `Darkest Hour.exe` is already running.**
- **Inform the user of expected wall-clock runtime** (`~28.6s/month` with ocean parking, `~34.3s/month` without; `~8 min/game-year`).
- **Explain the pause control:** `Scroll Lock` **ON** = run freely; `Scroll Lock` **OFF** = pause requested (alternatively create `<theatre>_tuning/PAUSE`).

```powershell
python .agents/skills/dh-theatre-tuning/scripts/dh_runner.py `
  --run-id <iter_name> `
  --theatre-config <theatre>_tuning/theatre.json `
  --ui-config <theatre>_tuning/ui_coords.json `
  --work-dir <theatre>_tuning `
  --runs 5 `
  --max-year 1939 `
  --max-month 9 `
  [--early-abort] [--no-ocean-park] [--no-midmonth] [--no-scroll-lock]
```

Each run automatically archives under `<theatre>_tuning/runs/<run_id>/`:
- `theatre_config.json` (self-contained snapshot of the scoring config)
- `saves/YYYY_MM.eug`, `stem/stem_YYYY_MM.csv`, `screens/*.png`, `logs/{history,SwitchAI,savedebug}.txt`
- `run_meta.json` (timings, stop reason, `git status`, `git diff` SHA-256)
- `metrics.json`, `report.md`, `timeline_programmatic.png`, `timeline_diplomatic.png`

---

## Phase 5: Quantitative Analysis & Comparison

Use [dh_analyze.py](./scripts/dh_analyze.py) and [dh_map.py](./scripts/dh_map.py) (both auto-detect `<run_dir>/theatre_config.json` when analyzing archived runs):

```powershell
python .agents/skills/dh-theatre-tuning/scripts/dh_analyze.py --theatre-config <theatre>_tuning/theatre.json save <path/to/save.eug> [--stem <csv>]
python .agents/skills/dh-theatre-tuning/scripts/dh_analyze.py run <theatre>_tuning/runs/<run_id>
python .agents/skills/dh-theatre-tuning/scripts/dh_analyze.py compare "<theatre>_tuning/runs/iter_*" [--side COMBINED]
python .agents/skills/dh-theatre-tuning/scripts/dh_map.py --theatre-config <theatre>_tuning/theatre.json save <path/to/save.eug> <out.png>
```

**Generalized 100-point scorecard:** `side_a` cores (`25`), `side_b` heartland late (`15`), strategic corridors (`15`), pockets/order/cutoffs (`20`), outcome & victory timing (`25`), plus province flips/yr, ping-pong flips/yr, friendly transit %, SR %, dig-in, empty front %, and relocations/div-yr.

**Diagnostic checklist before tuning AI aggressiveness:**
- Itemized `TC_load / TC_cap (TC_eff%)` (land/oil, air, naval, occupied, SR)
- Supply/oil/fuel outliers in `db/units/` (compare vs `Darkest Hour Full` and `TRP`)
- Regular divisions pinned overseas due to missing `garrison.area_multiplier` caps
- `Grand Offensive` (`1300002`) timing asymmetry between sides
- Actual AI file switch dates in `SwitchAI.txt`
- `stem_debug.csv` province demand anomalies and `air_marshal` mission assignments (`NONE` / neutral airspace / sea zones)

---

## Phase 6: Iteration & Isolated Binary Mini-Tests

1. Make the smallest targeted data/AI/event change addressing the measured bottleneck.
2. Validate every edited mod file: `Latin-1` with unchanged pre-existing non-ASCII byte count, `brace_diff == 0`, clean `git diff`, and `0` `savedebug.txt` errors on next load.
3. Log the change, hypothesis, batch IDs, and scorecard delta in `<theatre>_tuning_log.md`.
4. **If an engine bug is suspected:** Inspect the routine in Ghidra / `x32dbg`, build isolated mini-test scenarios first to verify the patch independently, and only then re-run the full multi-run theatre benchmark.
5. **Convergence & closure:** Once the target batch meets historical criteria consistently (e.g., `5/5`, mean `>= 90/100`), update `PLAN.md` and `<theatre>_tuning_log.md`, record any deferred cross-theatre bugs, and leave commits to the user.
