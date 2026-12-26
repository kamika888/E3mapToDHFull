# Patch 57 - Engine Hour-Tick & Render Performance Optimizations

**Status:** Implemented & Verified (2026-12-26). Bundled in [`tools/patch_darkest_hour.bat`](../../../tools/patch_darkest_hour.bat) and game-root `patch_darkest_hour.bat`; generator in `speedtest_bench/gen_patch57.py` (`908` insns, `code=3391B @ 0x00DF2500..0x00DF323F`, `data=224B @ 0x00DF2000`, `str=59B @ 0x00DF2300`, `13` hooks + `2` inline 64 B fast-paths, `bad_targets=0`).
**Target Engine:** Darkest Hour v1.05.2 (32-bit x86 PE, Image Base `0x00400000`, Vanilla Checksum `TENE`, upgraded from Patch 56).
**Pre-Patch Binary SHA256:** `E9D71906EE3C84A4223DF9B719D75C75200B0EEB3D4298AE9226EFB10B64529A`.
**Active Binary SHA256 (`Darkest Hour.exe` == `Darkest Hour_modified.exe`):** `E1C730F03DB41AE2C641B7AFD2A945BD206E6D43B0E68F167A130FB5530274F7`.
**Design Constraint:** Strictly zero gameplay, AI, RNG (`_rand()`), `g_pGraphTable`, or multiplayer lockstep behavior changes. Delivered entirely inside existing free `.mod` code caves (`0x00DF2000..0x00DF8FFF`, 28 KB, no PE resize, no external DLLs).

---

## 1. Benchmark Baseline (`SPEEDTEST`, April 1 -> June 1, 1942)

Captured at `set_gamespeed = 7` (max speed, windowed `1910×1010`, observer `U57`) via `speedtest_bench/run_speedtest.py` (`xperf` ETW stackwalk + 1 ms QPC polling of `[0x00893530]+0x14`):

| Run | Configuration | Wall-Clock (s) | Ticks | Mean ms/hr | Notes |
|---|---|---:|---:|---:|---|
| `run_00_with_logs` | Patch 56 + debug loggers enabled | `145.660` | `1,438` | `101.29` | `savedebug.txt` +546 KB, `LogDiploAI.csv` +13 KB, `SwitchAI.txt` +6 KB |
| `run_01_clean_baseline` | Patch 56 + debug loggers disabled | `136.603` | `1,438` | `95.00` | `-9.06 s (-6.2%)`; `LogDiploAI/SpyAI/SwitchAI/Country` delta = `0 B` |

*(Note: `mimalloc` (`winmm.bak`) is intentionally left aside due to known MP issues and minimal `ntdll.dll` share (`2.63%`). `AirIntelSampleChance` is untouched as it alters behavior.)*

### Clean Baseline Top Hotspots (`run_01_clean_baseline`, `137,469` DH CPU samples)

| Hotspot | Daily `00:00->01:00` | Normal Hours `02:00..00:00` | Root Cause |
|---|---:|---:|---|
| **`FUN_004df7a0` (Map Lightmap Redraw)** | **`30.81%` incl** | **`26.72%` incl** | `CMap::HandleCommand` (`0x004d7b01`) calls `FUN_004dcb20` + sets `DAT_008477b0 = 1` every hour in every mapmode, forcing `CMap::Draw` (`0x004e0198`) to mark all ~1,920 visible `32×32` tiles dirty and re-decode lightmap quadtrees. |
| **Patch 18 STEM (`0x00dd189e` / `0x00dd0211`)** | `9.03%` incl | `7.78%` incl | Recomputes x87 `pow(GDE/0.80, GDEWeight)` (`0x00dcf48d..0x00dcf4ee`, **`1.23%` self** on page `0x00dcf400`) per division per hour despite GDE being constant per country. |
| **`FUN_00417580` + `FUN_004173d0`** | `2.92% + 0.87%` self | `3.65% + 1.02%` self | Linear linked-list search calling virtual comparator `vtable[+0x0c] = FUN_004173d0` (`return a == b;`) on every node. |
| **`MOD:Cave_P25_CanSeaReach`** | *(low)* | **`3.58%` self** | Single-slot `(CCountry*, hour)` cache thrashes when countries alternate in the same hour (`94.0%` of calls from `FUN_004cc4d5` / `FUN_0044eb6c`). |
| **`FUN_0057ae50` / `apphelp.dll`** | `3.72%` incl | `3.26%` incl | Windows 16-bit DirectDraw primary surface DWM shim stall on `Unlock`. Tested separately with drop-in `DDrawCompat` (`ddraw.dll`). |
| **`FUN_007a8730` (`_stricmp`)** | **`1.47%` self** | **`1.27%` self** | Takes CRT `LOCK INC`/`LOCK DEC` barrier and per-char locale call even on first-byte ASCII mismatches (`1,687` stacks from `FUN_005beaed`). |
| **`FUN_00459ed0`** | `1.20%` self | `1.05%` self | Same linear linked-list pattern across 6 vtables, all sharing `vtable[+0x0c] = FUN_00457e50` (`return a == b;`). |
| **`FUN_004318d0` / `FUN_00431220` / `FUN_00431800`** | `0.82% + 0.79%` self | `1.08% + 0.81%` self | Recursive DFS cleanup `FUN_00431800` traverses neighbor edges to zero 5 A* fields (`+0x474/+0x478/+0x47c/+0x480/+0x181`). |
| **`FUN_004e5a40` (`IsNight`)** | `0.74%` self | `0.70%` self | Repeatedly calls `FUN_004ec380` (x87 `fsin()`) for the same `(province, current_hour)`. |

---

## 2. Architectural Analysis: Multithreading & Multiplayer Lockstep

- **Why Darkest Hour is single-threaded:** `99.84%` of DH CPU samples execute on the main thread. All 5 `CreateThread` sites (`0x0074e330`, `0x0074fcc0`, `0x00743f00`) belong strictly to WinSock/ValkyrieNet lobby/network code.
- **Lockstep MP constraints:** Tick pacing (`FUN_0042ccc0`) reads speed table `DAT_0083b050 = [500, 250, 100, 50, 25, 10, 5, 2]` ms/hr, hard-clamps `if (ticks > 1) ticks = 1`, and broadcasts lockstep command `0x131` with `_rand()` seed via `FUN_00565ca0`. Every simulation subsystem mutates global shared linked lists, `CProvince`, `CCountry`, and the single global CRT `_rand()` state without locks.
- **Implication:** General simulation multithreading is unsafe without a full engine rewrite and risks MP desyncs. The highest-leverage, strictly safe wins are:
  1. Eliminating redundant work every hour (incremental lightmap redraw, multi-country reachability caching, exact per-hour/per-country memoization, guarded devirtualization, flat A* cleanup, ASCII `_stricmp` fast-path).
  2. Optional idle-mouse max-speed render throttling (single-player only, guarded against stale clicks).
  3. Independent A/B testing of `DDrawCompat` (`ddraw.dll`) for the DirectDraw shim stall.

---

## 3. Memory Layout & Hook Inventory

Allocated in free `.mod` space after Patch 56 (`0x00DF2000..0x00DF8FFF`, file offset `0x004AD000..0x004B3FFF`, VA-to-file delta `0x00945000`, no PE resize):
- `DATA_VA = 0x00DF2000` (config globals, runtime pointers, cache metadata)
- `STR_VA  = 0x00DF2200` (INI section/key strings)
- `CODE_VA = 0x00DF2400` (loader + caves, limit `0x00DF9000`)
- **Loader chain:** Retargets Patch 56's loader tail `jmp 0x00dcb6f0` at `0x00DF052F` -> `Loader_P57_ReadConfig` -> `0x00DCB6F0`.

### Stage 57A — Incremental Map Lightmap Redraw
- **Hook `Hook_P57_LoaderChain` (`0x00DF052F`, 5 B):** Chains config reader for `[Engine] EnableIncrementalMapRedraw` (default `1`) and `[Engine] MaxSpeedRenderIntervalMs` (default `0` during Stage A/B, benchmarked at `0` vs `100` in Stage C).
- **Hook `Hook_P57A_MapDrawDirty` (`0x004E0198`, 7 B):** Replaces `mov al, [0x008477b0]; sub edi, ecx`.
  - On `pass == 0` (`[ESP+0x34] == 0`) with `DAT_008477b0 != 0` and unchanged camera, zoom, viewport, mapmode, surface pointer, overlay pointer, province array pointer/count, and valid palette snapshot:
    - Diffs `(prov+0x142 & 0xFF) | ((prov+0x13e & 0xFF) << 8)` against a lazy-allocated 16 KB `uint16_t[8192]` snapshot buffer.
    - For changed provinces (`i > 0`), maps `boundbox.tbl` rect `[+0x3b2..+0x3be]` to visible `32×32` tile indices in `DAT_00a9840c` with a `±1` tile margin and `0x7500` X-wraparound handling.
    - Unmapped placeholders `(29952, 11520, 0, 0)` (32 verified in `map/Map_3/boundbox.tbl`) are skipped; any other inverted/empty bbox falls back cleanly to full-screen redraw.
    - If 0 visible tiles changed, skips `FUN_004df7a0` completely (jumps to `0x004e030a`).
    - If ?1 visible tile changed, jumps to `0x004e026c` so `FUN_004df7a0` decodes **only** dirty tiles.
  - On `pass != 0`, jumps cleanly to `0x004e030a` without touching the snapshot.
- **Hook `Hook_P57A_BuildLUT` (`0x004D82C3`, 7 B):** Invalidates `g_bMapSnapValid = 0` whenever `FUN_004d7db0` rebuilds the color LUT.

### Stage 57B — Core Zero-Behavior-Change CPU Fixes
1. **Patch 25 345-Slot `(CCountry*, hour)` Cache (`0x00DD692E`, 7 B):**
   - Replaces the single-slot cache in `Cave_P25_CanSeaReach` with 345 direct-indexed slots (`tag = [pCountry+6]` for `0..343`, fallback slot `344`).
   - Lazy-allocated via `VirtualAlloc`: `345 * aligned_num_provs` bytes (`~2.77 MB`), shared `4 * num_provs` BFS queue, and `345 * 24` bytes per-slot metadata (`pCountry, game_ptr, prov_ptr, date_lo, date_hi, next_comp_id`).
   - Preserves exact Patch 25 `[AI] EnableGraphSeaReachability` gate, reload checks, and `comp_count < 0xff` guard.
2. **In-Place Guarded Fast-Paths (`0x00417580` & `0x00459ED0`, 64 B each):**
   - Guards `dword ptr [vtable + 0x0c] == expected_eq_fn` (`0x004173d0` / `0x00457e50`), then runs inline `cmp [node], val` with zero callee-saved pushes and zero indirect calls. Falls back to the exact original virtual loop in `.mod` if any subclass ever overrides `+0x0c`.
3. **Patch 18 80-Bit `TBYTE` Per-Country GDE `pow()` Cache (`0x00DCF48D`, 6 B):**
   - Lazy-allocated `344 * 16` byte cache (`cached_gde_bits`, `valid`, `tbyte factor_80bit`).
   - On hit (`tag < 344 && valid && cached_gde_bits == [pCountry+0xe30a]`), loads `FLD tbyte ptr [slot+6]; FMUL dword ptr [ESP]`.
   - On miss, runs the exact existing `0x00dcf490..0x00dcf4e2` x87 `FYL2X/F2XM1/FSCALE` sequence, saves `FLD ST(0); FSTP tbyte ptr [slot+6]` (preserving `ST(0)`), and multiplies by `[ESP]`.
   - *(Note: `g_pGraphTable + 0x80000` hourly zeroing is intentionally preserved because Patches 18, 35, and 46 reference `+0x80000`.)*
4. **Per-Hour `IsNight` Cache (`0x004E5A40`, 5 B):**
   - 8 KB byte array (`0=unknown, 1=day, 2=night`) keyed by `(date_lo, date_hi, DAT_00ab27b4)`.
   - On first miss per `(prov_id, hour)`, invokes retail `FUN_004ec380` directly and caches `(AL & 1) + 1`.
5. **Iterative Flat-Array A* Cleanup (`0x0043124C`, `0x0043145D`, `0x0043151F`, `0x004315D1`):**
   - Verified all 12 `CPathFinder` vtables: 11 have `vtable[+0x44] = 0x00458250` (`RET 4`), and the 12th (`0x007f6480`) has `0x00432b40` (only sets `prov+0x181 = 1` on the single passed province).
   - Tracks visited provinces in `g_AStarTouched[8192]` with 1-byte generation-stamp dedup (`g_AStarMark[8192]`), clearing all 5 fields (`+0x474`, `+0x478`, `+0x47c`, `+0x480`, `+0x181`) linearly on exit. Falls back to original `FUN_00431800` if `count >= 8192`.
6. **ASCII First-Byte Fast-Path for `_stricmp` (`0x007A8730`, 5 B):**
   - Only when both first bytes are `< 0x80` and differ after ASCII case-folding (`A..Z -> a..z`), returns `-1`/`+1` immediately without taking the CRT `LOCK INC`/`LOCK DEC` barrier or calling `_tolower`. Any match or non-ASCII byte falls straight through to the exact original locked CRT implementation.

### Stage 57C — Optional Idle-Mouse Max-Speed Render Throttling
- **Config:** `[Engine] MaxSpeedRenderIntervalMs` (`0` = disabled/always render, `100` = 10 FPS cap when idle).
- **Hooks:** `FUN_007901b0` at `0x0079026A` (before `RenderAll` / `FUN_006d09e0`) and `0x00790B09` (before `FUN_00583f10` Present), sharing a per-frame `g_bSkipFrameRender` flag.
- **Safety guards (all must pass to skip a frame):**
  1. `MaxSpeedRenderIntervalMs > 0`
  2. In-game (`DAT_00893530 != 0`, `*DAT_00d12b40 != 0`) and `set_gamespeed == 7`
  3. **Date advanced this frame** (`[DAT_00893530+0x14]` changed since previous frame — automatically disables throttling whenever paused, auto-paused, or between ticks)
  4. **Dialog/popup list unchanged** (`[0x00d13360]+0x16/+0x1a` unchanged — immediately renders when any event/message popup opens or closes)
  5. **Single-player** (`FUN_0042e910() == 0`) and not loading/screen-changing (`DAT_00893750[3] == 0`)
  6. Mouse stationary for `>= 250 ms` (`[DAT_00893530+0x20] - DAT_00bd13f4 >= 250`) and no mouse drag (`DAT_00bd13ec == 0`)
  7. `timeGetTime() - g_LastRenderTick < MaxSpeedRenderIntervalMs`
- **Stale-click protection:** Moving the mouse toward any unit/button immediately cancels throttling >200 ms before the click arrives, guaranteeing the screen is synchronized before any click is processed.

---

## 4. INI Configuration (`db/mod_settings.ini`, `Latin-1`)

| Section | Key | Default | Description |
|---|---|---:|---|
| `[Engine]` | `EnableIncrementalMapRedraw` | `1` | `1` = redraw only dirty lightmap tiles when camera/zoom/mapmode are unchanged (pixel-identical); `0` = vanilla full-screen redraw. |
| `[Engine]` | `MaxSpeedRenderIntervalMs` | `100` | Minimum ms between rendered frames at max speed (`speed == 7`) in SP while mouse is idle `>= 250 ms`. `0` = always render every frame (vanilla). |

---

## 5. Verification & Results (`SPEEDTEST`, April 1 -> June 1, 1942, 1,438 ticks)

| Stage | Wall-Clock (s) | Mean ms/hr | Delta vs Clean | Speedup vs Clean | DH Samples | Notes |
|---|---:|---:|---:|---:|---:|---|
| `run_00_with_logs` | `145.660` | `101.29` | `+9.06 s` | `0.94x` | `140,058` | Patch 56, debug logs enabled |
| `run_01_clean_baseline` | `136.603` | `95.00` | `—` | **`1.00x`** | `137,469` | Patch 56, debug logs off |
| `run_02_patch57a` | `92.787` | `64.53` | `-43.82 s (-32.1%)` | **`1.47x`** | `93,998` | Incremental lightmap redraw (0 skipped frames) |
| `run_03_patch57ab` | `87.352` | `60.75` | `-49.25 s (-36.1%)` | **`1.56x`** | `87,761` | + Core CPU fixes (0 skipped frames) |
| `run_04_patch57c_100ms` | **`81.297`** | **`56.54`** | **`-55.31 s (-40.5%)`** | **`1.68x`** | `82,611` | + Idle-mouse render cap `100 ms` (`1.79x` vs `run_00`) |
| `run_05_ddrawcompat` | `80.939` | `56.29` | `-55.66 s (-40.7%)` | `1.69x` | `83,819` | `DDrawCompat v0.7.2` A/B test (`-0.36 s / -0.44%` vs `run_04` — **not bundled**) |

### Per-Hotspot ETW Impact

| Hotspot | `run_01` (Clean) | `run_02` (57A) | `run_03` (57AB) | `run_04` (57ABC) | Result |
|---|---:|---:|---:|---:|---|
| `FUN_004df7a0` (Lightmap redraw, incl) | `35,678` (26.7%/30.8%) | *Gone from Top 25* | *Gone* | *Gone* | Eliminated on static frames |
| `MOD:Cave_P25_CanSeaReach` (normal self) | `3,951` (3.58%) | `3,973` (5.56%) | `184` (0.21%) | `230` (0.28%) | **`-95%`** via 345-slot cache |
| `PATCH18@0x00dcf400` (GDE `pow()` self) | `1,692` (1.23%) | `1,679` (1.79%) | *Gone from Top 20* | *Gone* | Eliminated via 80-bit TBYTE cache |
| `FUN_004173d0` (virtual eq self) | `1,302` | `1,246` | *Gone from Top 25* | *Gone* | Eliminated via guarded devirt |
| `FUN_00431800` (A* DFS cleanup self) | `~665` | `670` | *Gone from Top 25* | *Gone* | Eliminated via flat touched array |
| `FUN_007a8730` (`_stricmp` self) | `1,694` | `1,697` | `1,234` | `1,482` | **`-27%`** (`run_02` -> `run_03`) |
| `FUN_0057ae50` / `apphelp.dll` (incl) | `4,351` | `4,305` | `4,239` | `1,897` | **`-55%`** via 100 ms idle cap |
| Daily `00:00->01:00` total samples | `20,163` | `17,437` | `13,114` | `12,466` | **`-38.2%`** |

### `DDrawCompat v0.7.2` A/B Decision
Tested official `DDrawCompat v0.7.2` (`ddraw.dll`, `3,653,632` B) in game root on top of Patch 57 Stage ABC (`100 ms`). It eliminated `apphelp.dll` / `FUN_0057ae50` and cut `kernel_unmapped` (`5,965` -> `2,192`), but replaced that work with `4,472` exclusive samples inside `ddraw.dll` software-to-D3D9 surface conversion. Net wall-clock delta was **`-0.36 s` (`-0.44%`)**, within run-to-run noise, so **`ddraw.dll` was removed and is not bundled**.

### Integrity & Safety Checks
- **Generator check:** `python speedtest_bench/gen_patch57.py --stage ABC --render-interval 100 --check` -> `908 insns, code=3391B @ 0x00DF2500..0x00DF323F, data=224B, str=59B, hooks=13, iat_gtc=0x007E3254, bad_targets=0` (+ 2 inline 64 B fast-paths at `0x00417580` / `0x00459ED0`).
- **Patcher verification:** `PS_SYNTAX_ERRORS = 0`, `tools/patch_darkest_hour.bat` == game-root `patch_darkest_hour.bat`, `-Verify` exit `0`, `Darkest Hour.exe` == `Darkest Hour_modified.exe` (`SHA256 = E1C730F03DB41AE2C641B7AFD2A945BD206E6D43B0E68F167A130FB5530274F7`), `Sig57Patch` passes.
- **INI encoding:** `db/mod_settings.ini` saved strictly in `Latin-1` (`cp1252`).
- **Progression sanity:** `history.txt` shows 90 normal WWII diplomatic/event entries across April–May 1942 with zero engine errors or anomalies (note: DH seeds `_rand()` from wall-clock time on launch; Patch 57 does not alter `_rand()` call order, AI logic, or `g_pGraphTable` contents).
- **Visual & input verification:** *(Confirmed via screenshots `verify_01_initial.png`, `verify_02_europe_select.png`, `verify_03_after_run.png`.)*
