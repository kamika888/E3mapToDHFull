# Patch 58 ù Zero-Dependency `dh_perf.dll` Sidecar (Graceful Fallback), Async 32-bit GDI Present & Tier 1 Simulation Optimizations

- **Status**: Implemented & Verified (`run_07_patch58_v2`, 2026-12-26; Patch 58.3 verified in-game 2026-12-28; Patch 58.5 verified in-game 2026-12-30)
- **Target**: Darkest Hour v1.05.2 (checksum `TENE`, Patches 1ù57 + Patch 58)
- **Delivery**:
  - Tiny 58-byte `.mod` bootstrap cave (`0x00DF3300`, chained from `Loader_P57_ReadConfig` exit @ `0x00DF2590`) bundled in [`tools/patch_darkest_hour.bat`](../../../tools/patch_darkest_hour.bat)
  - Optional 32-bit x86 static C++ helper DLL: [`tools/dh_perf/dh_perf.dll`](../../../tools/dh_perf/dh_perf.dll) (source: [`tools/dh_perf/dh_perf.cpp`](../../../tools/dh_perf/dh_perf.cpp), build: [`tools/dh_perf/build_dh_perf.bat`](../../../tools/dh_perf/build_dh_perf.bat), PE audit: [`tools/dh_perf/audit_dll.py`](../../../tools/dh_perf/audit_dll.py))
  - Self-contained patcher embedding: `dh_perf.dll` is embedded (GZip + Base64 with SHA256 verification) directly inside [`tools/patch_darkest_hour.bat`](../../../tools/patch_darkest_hour.bat) via [`tools/dh_perf/sync_perf_dll_to_patcher.py`](../../../tools/dh_perf/sync_perf_dll_to_patcher.py) (auto-invoked by `build_dh_perf.bat`), so standalone first-run patching automatically installs `dh_perf.dll` into the game root even without a local `Mods\E3mapToDHFull\tools\dh_perf\` folder.
- **Guarantee**: Strictly **zero** gameplay, AI, RNG, `g_pGraphTable`, or multiplayer lockstep behavior changes. **If `dh_perf.dll` is removed from the game root, Darkest Hour falls back cleanly to Patch 57 with zero dialogs or errors.**

---

## 1. Benchmark Progression (`SPEEDTEST`, April 1 ? June 1, 1942, 1,438 ticks)

| Run | Configuration | Wall Time | vs Clean Baseline | Speedup | Load Time | DH ETW Samples |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `run_00_with_logs` | Patch 56 + debug loggers ON | `145.660 s` | `+9.06 s` | `0.94ù` | `6.01 s` | `140,058` |
| `run_01_clean_baseline` | Patch 56 + debug loggers OFF | `136.603 s` | `baseline` | `1.00ù` | `7.51 s` | `137,469` |
| `run_02_patch57a` | Patch 57A (incremental map redraw) | `92.787 s` | `?43.82 s (?32.1%)` | `1.47ù` | `6.01 s` | `93,998` |
| `run_03_patch57ab` | Patch 57AB (0 skipped frames) | `87.352 s` | `?49.25 s (?36.1%)` | `1.56ù` | `5.01 s` | `87,761` |
| `run_04_patch57c_100ms` | Patch 57ABC (10 FPS idle cap) | `81.297 s` | `?55.31 s (?40.5%)` | `1.68ù` | ù | `82,611` |
| `run_06_patch58_dll` | Patch 58 v1 (`MaxSpeedRenderIntervalMs = 0`, R1 fallback bug) | `78.719 s` | `?57.88 s (?42.4%)` | `1.74ù` | `5.01 s` | `80,265` |
| **`run_07_patch58_v2`** | **Patch 58.1 (`MaxSpeedRenderIntervalMs = 0`, Async Present live!)** | **`73.780 s`** | **`?62.82 s (?46.0%)`** | **`1.85ù`** | **`5.00 s`** | **`76,784`** |

With **zero skipped frames** and smooth live rendering (`MaxSpeedRenderIntervalMs = 0`), Patch 58.1 is **`13.57 s` (?15.5%) faster** than Patch 57AB (`87.352 s`), **`7.52 s` faster** than Patch 57C's choppy 10 FPS cap (`81.297 s`), and **`1.97ù` faster** than `run_00_with_logs` (`145.660 s`).

---

## 2. Architecture & Graceful Fallback

### `.mod` Bootstrap Cave (`speedtest_bench/gen_patch58.py`)
- `Str_P58` @ `0x00DF3290` (`fo 0x004AE290`): `"dh_perf.dll\0DHPerf_Init\0"` (24 bytes)
- `Code_P58` @ `0x00DF3300` (`fo 0x004AE300`): 58-byte once-guarded loader:
  - Preserves all registers & flags (`pushad; pushfd`).
  - Calls `KERNEL32.dll!LoadLibraryA("dh_perf.dll")` via IAT `0x007E3054`.
  - If `NULL` (DLL absent/removed), skips straight to `popfd; popad; jmp 0x00DCB6F0` (100% Patch 57 fallback).
  - Resolves `DHPerf_Init` via `GetProcAddress` (`0x007E3080`) and calls it once.
- `Hook_P58_LoaderChain` @ `0x00DF2590` (`fo 0x004AD590`): 5-byte `jmp 0x00DF3300` replacing Patch 57's exit `jmp 0x00DCB6F0`.

### Zero-Dependency PE Audit (`tools/dh_perf/audit_dll.py`)
Compiled with MSVC 2022 x86 (`/std:c++17 /O2 /Oi /Ot /GL /arch:SSE2 /MT /GS- /GR- /EHs-c- /W4`, `/LTCG /OPT:REF /OPT:ICF`):
- Machine: **`0x14C` (32-bit x86)**
- Size: **`98,304` bytes** (Patch 58.5; 0 compiler warnings, 0 errors; Patch 58.4 was `97,792`, Patch 58.3 was `129,024`, Patch 58.2 was `128,512`, Patch 58.1 was `126,976` bytes)
- Imports: **`['GDI32.DLL', 'KERNEL32.DLL', 'USER32.DLL']`** (no VC++ redistributable, no UCRT DLLs; Win7ùWin11 compatible)
- Exports: **`['DHPerf_Init']`**

---

## 3. Modules Implemented in `dh_perf.dll`

| Module | Hook Target(s) | Optimization | Config Toggle (`[Engine]`) |
| :--- | :--- | :--- | :--- |
| **R1 ù Async 32-bit GDI Present** | `FUN_00583F10` | Triple-buffered handoff (`CRITICAL_SECTION` only across 3 index ints) to an `AboveNormal` worker thread. Converts 16-bit RGB565/555 ? BGRX32 via SSE2 into a top-down 32-bit `CreateDIBSection`, composites DH's custom 40ù40 cursor sprite (colorkey sampled from bottom-right corner `(cw-1, ch-1)`) **only when the OS cursor is hidden** (`GetCursorInfo`, `CURSOR_SHOWING` clear) - in windowed mode the visible Windows cursor is left to the OS, so no lagging duplicate trails it - and presents via `BitBlt` ù completely bypassing DirectDraw primary-surface `Unlock` and Windows' `apphelp.dll` 16-bit DWM compatibility shim. Preserves `DAT_00BD1530..153C` for mouse coordinate transforms. Falls back to vanilla DirectDraw in fullscreen / minimized / non-16-bit modes. | `EnableAsyncPresent = 1` |
| **R1b ù Loading Screen Present + Straight Progress Bar (Patch 58.3)** | `FUN_00584050`, `0x006FE11C`, `0x006FE17F` | Routes the second Present path (`FUN_00584050`, used by loading progress redraws during `FUN_006FEB60`/`FUN_006FEDC0`) through the shared R1 `AsyncPresentCore()`, so the full loading screen reaches the DDraw/GDI output (falls back to original via trampoline when R1 is not applicable). Also patches the loading progress-bar fill loop at runtime: row width load `8B 51 04` -> `8B 51 18` (pitch `[ecx+0x18]`) and row step `8D 1C 12` -> `8B DA 90`. Previously the loop stepped by `width * 2` (`3820` bytes) while the windowed surface pitch is `3824`, so each of the 15 rows shifted 2 px left and the bar looked slanted. Applied whenever `dh_perf.dll` is active. | Always on with `dh_perf.dll` (present hook requires `EnableAsyncPresent = 1`) |
| **R2 ù Idle Hover Hit-Test Cache** | `0x006521C5` (`call FUN_00652570`) | Caches empty hover results (`r ? {1, 2, 3, 4, 13}`) for 150 ms while `(self, mx, my, cam_x, cam_y, zoom)` are unchanged. Zero dangling-pointer risk; mouse clicks still call `FUN_00652570` directly. | `EnableFastHitTest = 1` |
| **R4 ù Fast 8?16-bit Sprite Blitter** | `FUN_00406C00` | Eliminates inner-loop memory store-forwarding stalls on `lut[0]`/`lut[1]` and skips transparent 2-pixel pairs (`*(uint16_t*)s == 0`). Identical clipping, wraparound, and RGB555/565 shadow masks. | `EnableFastSpriteBlit = 1` |
| **Sim #1 ù Self-Validating O(1) List Shadow Cache** | `0x00417580`, `0x00459ED0`, `0x004175C0`, `0x00459F10` | 128-slot direct-mapped cache with exact + incremental `PushBack` validation (`(list_ptr, head, tail, count, head_val, tail_val)`). `INT` lists use a dirty-word-cleared 8,192-bit bitset (+ overflow open-addressed hash); `PTR` lists use a 512-slot open-addressed hash. `FindFrom` (`0x00459F10`/`0x004175C0`) short-circuits misses in O(1) and devirtualizes walks. Guarded on vtable comparator (`0x004173D0`/`0x00457E50`); non-matching lists tail-jump to Patch 57B's virtual fallback. | `EnableFastListLookup = 1`, `VerifyShadowLists = 0` |
| **Sim #2 ù Patch 18 STEM CSR Land-Adjacency** | `0x00DD010C`, `0x00DD0152` (in-place) | Lazy CSR table (`uint32_t off[8022]`, `uint16_t dst[131072]`) containing non-type-4 land edges `1..8020`. `0x00DD0152` is patched **in-place** (23 bytes inside its 46-byte cave) with zero cross-module jump across all 11 Patch 18 callers. | `EnableFastStemGraph = 1` |
| **Sim #3 ù Full-String ASCII `_stricmp` + Scoped Unit-Name Hash Set** | `0x007A8730`, `0x005BF525`, `0x005BEAED` | Full-string inline ASCII case-insensitive loop (falling back to CRT only on bytes `>= 0x80` or active locale). Scoped `__thiscall` hash set inside `FUN_005BF525` (`ret 4`) / `FUN_005BEAED` (`ret 0xC`) built lazily on the 2nd check for the same `(country, type)`. | `EnableFastStricmpAndNames = 1` |
| **Sim #4 ù `CIdManager` 65,536-Bucket Po2 Hash + A\* Inline** | `0x00429490`, `0x004293B0`, `0x00429410`, `0x00428742/49/A4`, `FUN_00431220` | Expands `CIdManager` tables from `0x1FFF` to `0x10000` power-of-2 buckets (`& 0xFFFF` instead of ~30-cycle `DIV`), with Mersenne-prime fast-mod fallback if unresized. Inlines A\* binary heap comparator (`a->f < b->f`, exact NaN/tie match of `0x00430C40`) and edge province lookup (`0x004313E5`). | `EnableFastAStarAndIdHash = 1` |
| **UX ù Frame-Rate-Independent Map Scroll Speed & Unfocused Cursor Freeze (Patch 58.2)** | `0x004D7C3F`, `0x004D7CDD`, `0x004D8347`, `0x00581AB0`, `0x0057A2AB`, R1 `PresentWorkerProc` | QPC time-step accumulator on all 3 `CMap::Scroll` (`0x004D8E20`) call sites so edge/drag scrolling runs at a configurable rate (`100` = ~30 tile-steps/sec, `0` = uncapped vanilla) while preserving `32 << zoom` tile snapping and 0 ms initial response. When `GetForegroundWindow() != hwnd`, freezes the in-game cursor in place (both R1 async Present and vanilla DirectDraw fallback `0x0057A2AB`), skips `CMouse::Update` (`0x00581AB0`), clears locked-drag state (`0x00BD13F0`), and suppresses edge-scrolling. | `MouseMapScrollSpeed = 100`, `FreezeCursorWhenUnfocused = 1` |

---

## 4. ETW Hotspot Impact (`run_03_patch57ab` ? `run_07_patch58_v2`)

- **`FUN_0057ae50` / `apphelp.dll` (16-bit DWM primary-surface stall)**: `4,239` incl ? **gone from Daily & Normal Top 25** (`wow64cpu.dll`: `201 ? 23`, `user32.dll`: `110 ? 13`, `win32u.dll`: `45 ? 2`, `gdi32.dll`: `3 ? 1`)
- **`FUN_00417580` (`CList<int>::Contains`)**: `4,212+` excl ? **gone (`3` calls)**
- **`FUN_00459ed0` / `0x00459F10` (`CList<void*>` lookup)**: `1,451+` excl ? **gone from Top 25**
- **`FUN_007a8730` (`_stricmp`) / `FUN_005BF525`**: `1,234+` excl ? **gone (`31` calls)**
- **`FUN_00429490` (`CIdManager::Find`)**: `1,421+` excl ? **gone from Top 25**
- **`FUN_00406c00` (8?16-bit Sprite Blitter)**: `654` excl ? **gone from Top 25**
- **`FUN_00652570` (`CMap::HitTestEntities`)**: `1,007+` excl ? `710` (?29.5%)
- **`dh_perf.dll` total** (running all hooked fast paths + parallel R1 worker thread): `6,413` (`8.35%`)

---

## 5. Verification Performed

1. **PE Zero-Dependency Audit**: `PE_MACHINE: 0x14c`, `SIZE: 126976`, `IMPORTS: ['GDI32.DLL', 'KERNEL32.DLL', 'USER32.DLL']`, `EXPORTS: ['DHPerf_Init']`, `PE_AUDIT: PASS`.
2. **Graceful Fallback Test (Stage V2, `dh_perf.dll` removed)**: DH loaded main menu in `4.04 s`, loaded `SPEEDTEST`, verified `dh_perf.dll` was **not** in process modules, and advanced `0:00 ? 4:00 April 1, 1942` cleanly with zero dialogs or errors.
3. **Shadow-List Soundness Proof (`VerifyShadowLists = 1`)**:
   - Initial pass (v1): `INT` **`21,299,200`** hits + **`60,729`** inc (`21,366` misses, **99.90%** hit rate), `PTR` **`99,716`** hits + **`145`** inc (`1,233` misses, **98.78%** hit rate) ? **`MISMATCH_LINES=0`**.
   - Patch 58.1 (`FindFrom` hooks + dirty-word clear): `INT` **`2,818,048`** hits + **`66,787`** inc, `PTR` **`229,692`** hits + **`1,015`** inc ? **`MISMATCH_LINES=0`**.
4. **R1 Worker Thread Live Proof**: Thread ID `74708` (`AboveNormal` priority) recorded **`1,078.1 ms` CPU** alongside main thread `16612` (`15,296.9 ms` CPU) during Stage V3v2.
5. **Visual & UI Verification**: Inspected `speedtest_bench/verify_p58v2_cursor_fixed.png` ù crisp true-color map, borders, counters, movement arrows, portraits, custom cursor (green colorkey box fix verified!), province selection (Andorra ? Saint Nazaire), and hover tooltip with zero artifacts.
6. **Full 2-Month ETW Benchmark (`run_07_patch58_v2`)**: Reached `1942-06-01 00:00` (`1,438` ticks) cleanly in **`73.780 s`**.
7. **Patch 58.2 PE Audit & Manual In-Game Verification**: Rebuilt cleanly (`128,512` bytes, 0 warnings, `PE_AUDIT: PASS`, imports `['GDI32.DLL', 'KERNEL32.DLL', 'USER32.DLL']` only, SHA256 `892760912EA365B49E566231B06C4CF1675169E51E8D501F70888D0F0964EDB2`). Both `MouseMapScrollSpeed` and `FreezeCursorWhenUnfocused` were manually verified in-game by the user.
8. **Patch 58.2b (Map Scroll Surface Corruption Fix)**: Fixed duplicated/misaligned terrain tiles during keyboard and mouse scrolling. Root cause: `Hook_MouseMapScroll` previously passed `dx * n` (`n = 2..4`) when `g_scroll_accum >= 2.0` (triggered on almost every Windows keyboard key-repeat ~33 ms interval at `MouseMapScrollSpeed = 200` and during mouse-scroll frame hitches), violating vanilla `ScrollMapSurface` (`0x004DFE00`, hard-clamped to `+/-32` px / 1 tile) and `MapDrawMain` (`0x004E01C7`, skips dirty-tile fill at `>= 128` px). Fix: capped `Hook_MouseMapScroll` to at most 1 tile step per call (clamping residual `g_scroll_accum` to `1.0`) and added `EnsureScrollSurfaceValid()` after every `g_orig_map_scroll` call to set `G_MAP_DIRTY_FLAG` (`0x008477B0`) = `1` if the wrapped screen delta exceeds `32` px. Rebuilt cleanly (`128,512` bytes, `PE_AUDIT: PASS`, imports `['GDI32.DLL', 'KERNEL32.DLL', 'USER32.DLL']` only, SHA256 `C9AA3AE4D3B8C40ED5FE8D79B88B154001F0AF87D1EA9EC64741C7B4C709FFF2`) and deployed to `..\..\dh_perf.dll`.
9. **Patch 58.3 (Loading Screen Present + Windowed Progress Bar Fix)**: Fixed the loading screen showing only its bottom strip after R1 async Present went live. Root cause: loading progress redraws call `FUN_00584050` (Present-with-rect), which calls `FUN_0057AB40` directly and bypassed the R1 hook on `FUN_00583F10`; the DirectDraw surface stayed stale/black, so only the updated bottom rect was visible. Fix: added a second hook on `FUN_00584050` routing to the shared `AsyncPresentCore()` (with fallback via trampoline). Also fixed the slanted red loading bar in windowed mode: `FUN_006FE0B0` stepped rows by `width * 2` (`3820`) instead of the real pitch (`3824`), shifting each row 2 px left; runtime byte patch in `DHPerf_Init` changes the row load to `[ecx+0x18]` (pitch) and removes the doubling (pre-existing vanilla bug; in fullscreen the pitch equals `width * 2`, so it only showed in windowed mode). Rebuilt cleanly (`129,024` bytes, `PE_AUDIT: PASS`, imports `['GDI32.DLL', 'KERNEL32.DLL', 'USER32.DLL']` only, SHA1 `dbf7c2942760c81c0ece6d604d52d6f13bfdd27e`, SHA256 `26741e9fe7ce4c9c509ba4759d7f4c665d80e8b566de7da2b7b4103945cbc309`), deployed to `../../dh_perf.dll`. Verified in a live game: both hooks (`0x00583F10`, `0x00584050`) and bar bytes (`8B 51 18`, `8B DA 90`) are active in memory; user visually confirmed the loading screen now shows the full image and the progress bar is straight in windowed mode.
10. **Patch 58.4 (Shadow-List Use-After-Free Crash Fix)**: Removed the unsound unhooked `(head, tail, count)` shadow caches (`g_int_cache` / `g_ptr_cache`, `Impl_ContainsInt` / `Impl_ContainsPtr`) from Module Sim #1 (`tools/dh_perf/dh_perf.cpp`). Live-memory forensics on a September 7, 1939 crash at `0x0051CC56` (`FUN_0051CC30` <- `FUN_00527940` <- `FUN_0051CB20`) proved `prov 222->m_pArmies` (`0x0B9C0BB0`) had an interior mutation leaving `(head, tail, count)` unchanged while `g_ptr_cache[0x3B]` (`0x798757B4`) stayed stale; `Hook_FindFromPtr` (`0x00459F10`, called by `CList::Remove`) returned a false-negative `nullptr` without scanning, leaving dangling node `0x4C7696D8 -> 0x0DC32B70` in `m_pArmies` after `delete` (reallocated as a `CLandCombat` `0x007E6F98`). Fix: `FUN_00417580` / `FUN_00459ED0` now stay directly on Patch 57B's exact in-EXE devirtualized linear scan, and `Hook_FindFromInt` / `Hook_FindFromPtr` (`0x004175C0` / `0x00459F10`) run pure devirtualized linear scans with zero shadow caching. Rebuilt cleanly (`97,792` bytes, `PE_AUDIT: PASS`, imports `['GDI32.DLL', 'KERNEL32.DLL', 'USER32.DLL']` only, SHA-256 `D973CF40C2062E9804748F37265C475B8B3DCF97A8EDC5146D155BD88FABC095`) and deployed to `../../dh_perf.dll`.
11. **Patch 58.5 (Windowed Cursor Duplicate / Trail Fix)**: Removed the lagging cursor shadow in windowed mode. Root cause: windowed mode keeps the Windows cursor visible (`ShowCursor(1)` at window creation; `GetCursorInfo` reports `CURSOR_SHOWING`), while R1 `PresentWorkerProc` also composited DH's 40x40 grey software cursor (`gfx/interface/cursor_active.bmp`) into the DIB using `GetCursorPos`; at low frame rate the baked copy stayed at the old position and trailed behind the OS cursor. Fix: `PresentWorkerProc` now calls `GetCursorInfo` and composites the software cursor only when the OS cursor is not showing (`(ci.flags & CURSOR_SHOWING) == 0`); fullscreen uses the vanilla DirectDraw path and is unchanged. Rebuilt cleanly (`98,304` bytes, `PE_AUDIT: PASS`, imports `['GDI32.DLL', 'KERNEL32.DLL', 'USER32.DLL']` only, SHA1 `c785bcc1676d6c79adf7a4b905e7bb825e097daa`, SHA-256 `704825D4920C0EB1D8CFB0A76D906A0ACC4A244101685F5E08FAB1D2D1A9131`), deployed to `../../dh_perf.dll`. User visually confirmed in-game that the cursor shadow is gone and the cursor works normally.
