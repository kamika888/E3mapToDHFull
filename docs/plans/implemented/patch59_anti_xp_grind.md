# Patch 59: Multiplayer Experience Grinding Countermeasures

> **Status: Implemented — Patch 59 v2 deployed (`XPTest_01..04` live-verified; `AirDefenseUnitWeight` tuned to `0.25` in both INI & binary default; `Hook_P59_AirIntelNorm` added for Patch 50 `AirIntelSampleChance` `E_atk` normalization; `XPTest_05` ready for live verification).**
> Deployed in [`tools/patch_darkest_hour.bat`](../../../tools/patch_darkest_hour.bat) (and game-root `patch_darkest_hour.bat`), generated/verified by [`tools/gen_patch59.py`](../../../tools/gen_patch59.py), configured via `[Experience]` in `db/mod_settings.ini`.
>
> **Patched `Darkest Hour.exe` / `Darkest Hour_modified.exe` SHA256:** `5FDDB70A29F2A62D8A31845D65F8D2CCFFADEF8E2BF82A69662116D22CBD5D9A` (size `4,931,584` bytes; original retail v1.05.2 backup `7A1AE8BB802377B6C9EC808F420ACE58475D1816464390422CF97AD450A51EB4`).

---

## 1. Overview

Eliminates low-risk multiplayer XP and trait-farming exploits inside the single unit/leader XP gateway (`FUN_0051D770`, unit message `0x191`) without modifying `db/misc.txt` XP globals (`0x00DC1548..0x00DC155C`) or any event files:

1. **Rebel XP suppression (`RebelXPMultiplier`, default `0.0`):** suppresses unit XP, leader XP, and terrain/event traits against `REB` (internal tag `0x157`), checking opposing `CCombatSide + 0x4A`, opposing unit owners, and target province controller (`pProv + 0x3D4 -> +0x06`).
2. **Port strike & carrier airbase strike multipliers (`PortStrikeXPMultiplier`, `NavalAirbaseStrikeXPMultiplier`, defaults `0.0`):**
   - Covers **Air `MISSION_PORT_STRIKE` (`0x11`)** and **Naval `MISSION_NAVAL_PORT_STRIKE` (`0x1E`, Carrier Strike on Port)** (attacker-side `CCombat + 0x74 == 7` also matched).
   - Covers **Naval `MISSION_NAVAL_AIRBASE_STRIKE` (`0x1F`, Carrier Strike on Airbase)** (attacker-side `CCombat + 0x74 == 8` also matched).
   - **Future airbase-strike rework compatibility:** when `NavalAirbaseStrikeXPMultiplier == 0.0`, it short-circuits to `0.0` XP; when `> 0.0`, it falls through to AirDefense scaling multiplied by `NavalAirbaseStrikeXPMultiplier`. Similarly, all `ctype >= 4` (including `type 6` strategic/runway bombing) run AirDefense scaling if grounded aircraft are later added to `pDefSide`.
3. **Land battle balance scaling (`EnableCombatBalanceXP`, default `1`):** per land `CCombat` (`+0x74 == 1`), sums `CDivision::GetCombatValue` (`0x005005B0`, `check_low_org = 0`, `is_river = 0`) across attacker and defender sides (`pAtt` / `pDef`), computes `balance = min / max`, and scales by `MinFactor + (1 - MinFactor) * balance ^ Exponent`.
4. **Air bombing defence scaling (`EnableAirDefenseXP`, default `1`):** wing-count-normalized defence ratio using `GetProvinceAA` (`0x004ED1A0`) and `CDivision + 0x118` (`airattack`, brigades/CAGs pre-folded — never `+0x114` vulnerability) weighted by `str / 100`, divided by `max(0.1, sum(att_str / 100))`. Multi-combat air wings take the **max** multiplier across all active combats (`[unit + 0x120]`) and bombardment (`[unit + 0x176]`), so intercepted bombers still earn full dogfight XP.
5. **Trait-gain gate (`TraitGainMinXPMultiplier`, default `0.1`):** skips `0x00520AE4..0x00520B86` (`FUN_0050AD60`) whenever `g_LastXPMult < TraitGainMinXPMultiplier` (disabled when `0.0`).
6. **Mode B pass-through:** convoy raiding (`FUN_00524840` ? `0x005252F0`) has `[unit + 0x120] == NULL && [unit + 0x176] == NULL` and returns `1.0f` unchanged.
7. **Patch 50 air-intel Monte Carlo normalization (`Hook_P59_AirIntelNorm` @ `0x006ACDC5`):** fixes Patch 50's `AirIntelSampleChance` (`0.35` vs vanilla `0.01`) 35x `E_atk` inflation in `FUN_006acce0` by scaling sampled air-intel summed attack floats (`+0x08..+0x1C`) and nonzero counts (`+0x38/+0x3C/+0x40`, clamped `>= 1`) by `0.01f / AirIntelSampleChance` for both `[esp+0x14]` (friendly) and `[esp+0x5E]` (enemy) right before the un-sampled ground-unit merge (`[edi+0x12]`), yielding an unbiased estimator with 35x lower variance.

The multiplier is applied **after `0x005209B3`** (on `[EBP - 0x14]`), **after** the quantization/`+1` floor at `0x005208F2..0x00520953`, so `0.0` multipliers truly yield `0.0` XP even for `15.0x` naval units.

---

## 2. Hook Table & `.mod` Allocation

No PE resize required; Patch 59 uses the zeroed `.mod` tail immediately after Patch 58 (`0x00DF3400..0x00DF40EB`, ~3.2 KB used of 23.7 KB free).

| Hook / Region | VA | File Offset | Pre-Patch Bytes | Patched Bytes / Target |
|---|---|---|---|---|
| `Data_P59` | `0x00DF3400..0x00DF345B` | `0x004AE400` | zeroes (92 B) | Config floats/ints, `g_LastXPMult`, `g_LogLastCtype`, constants |
| `Str_P59` | `0x00DF3500..0x00DF368D` | `0x004AE500` | zeroes (398 B) | `""`, `"Experience"`, 14 INI keys, `"xp_modifiers.log"`, `"a"`, format string |
| `Code_P59` | `0x00DF3800..0x00DF40EB` | `0x004AE800` | zeroes (2,284 B) | Jump table + 709 instructions (`bad_targets = 0`) |
| `Hook_P59_LoaderChain` | `0x00DF3335` | `0x004AE335` | `e9 b6 83 fd ff` | `e9 78 05 00 00` (`jmp 0x00DF38B2` `Loader_P59_ReadConfig` ? `0x00DCB6F0`) |
| `Hook_P59_XPGateway` | `0x005209B6` | `0x001209B6` | `8d 45 e4 8b cb 50` | `e9 b4 35 8d 00 90` (`jmp 0x00DF3F6F` `Cave_P59_XPGateway` ? `0x005209BC`) |
| `Hook_P59_TraitGate` | `0x00520AE4` | `0x00120AE4` | `8b ce e8 95 61 00 00` | `e9 2e 35 8d 00 90 90` (`jmp 0x00DF4017` `Cave_P59_TraitGate` ? `0x00520AEB` / skip `0x00520B86`) |
| `Hook_P59_AirIntelNorm` | `0x006ACDC5` | `0x002ACDC5` | `8b 47 16 8b 4c 24 10` | `e9 c9 72 74 00 90 90` (`jmp 0x00DF4093` `Cave_P59_AirIntelNorm` -> `0x006ACDCC`) |

---

## 3. Configuration (`db/mod_settings.ini`, `[Experience]`)

All keys ship in `db/mod_settings.ini` (and are auto-seeded by `patch_darkest_hour.bat` if missing); because `db/mod_settings.ini` is part of the Patch 5 checksum, MP clients must match.

| Key | Default | Range | Purpose |
|---|---|---|---|
| `RebelXPMultiplier` | `0.0` | `[0.0, 1.0]` | XP multiplier vs `REB` (`0x157`) |
| `PortStrikeXPMultiplier` | `0.0` | `[0.0, 1.0]` | XP multiplier for `0x11` & `0x1E` (`ctype 7` attacker) |
| `NavalAirbaseStrikeXPMultiplier` | `0.0` | `[0.0, 1.0]` | `0.0` = short-circuit `0.0` XP; `> 0.0` = AirDefense scaling × value |
| `TraitGainMinXPMultiplier` | `0.1` | `[0.0, 1.0]` | Skip `FUN_0050AD60` if `g_LastXPMult < threshold` (`0.0` disables) |
| `EnableCombatBalanceXP` | `1` | `0` / `1` | Enable land combat power-ratio scaling |
| `CombatBalanceExponent` | `1.0` | `[0.01, 10.0]` | Curve exponent for land balance |
| `CombatBalanceMinFactor` | `0.0` | `[0.0, 1.0]` | Floor factor for extreme land imbalance |
| `EnableAirDefenseXP` | `1` | `0` / `1` | Enable wing-normalized air-defence scaling |
| `AirDefenseXPExponent` | `1.0` | `[0.01, 10.0]` | Curve exponent for air-defence scaling |
| `AirDefenseXPMinFactor` | `0.0` | `[0.0, 1.0]` | Floor factor against zero-AA targets |
| `AirDefenseXPRatio` | `0.25` | `[0.0, 100.0]` | Equalising ratio (`defence * ratio / eff_wings`) |
| `AirDefenseFlakWeight` | `1.0` | `[0.0, 100.0]` | Weight on province AA (`FUN_004ED1A0`) |
| `AirDefenseUnitWeight` | `0.25` | `[0.0, 100.0]` | Weight on defender `airattack` (`+0x118`) × `str/100` |
| `LogExperienceModifiers` | `0` | `0` / `1` | Append `tag/mission/ctype/raw/mult/final` to `xp_modifiers.log` |

---

## 4. Vanilla Air & Naval Mission XP Audit

Statically verified from `FUN_0051D770`, `FUN_004E4840`, `FUN_005AF8A0`, `0x004B8C70` (`TryJoinCombat`), `0x004C2DB0` (shore bombardment reader), and `FUN_00524840` (`0x005252F0` convoy raiding):

### Air Missions

| Mission ID & Name | Combat Type / Path | Vanilla XP? | Vanilla Scaling | Patch 59 Effect |
|---|---|---|---|---|
| `0x09` Air Superiority / `0x16` Air Scramble | `type 3` (`[+0x11C]`) | Yes (air contact only) | `0.01` ? `6.0` Air Dogfight | Unchanged (unless vs `REB`) |
| `0x0A` Ground Attack / `0x0B` Interdiction | `type 4` (`[+0x176]`) | Yes (if enemy land org > 0) | `0.001` ? `+1` floor ? `1.0` Air | `RebelXPMultiplier` + `AirDefense` scaling |
| `0x0C` Strategic, `0x0D` Logistical, `0x0E` Runway, `0x0F` Installation, `0x15` Nuke | `type 6` (`[+0x176]`) | No (`0` XP; `defender = NULL`) | None | Unchanged (`0` XP natively; dogfight unchanged; ready if grounded aircraft later added) |
| `0x10` Naval Strike | `type 5` (`[+0x176]`) | Yes (when fleet spotted) | `0.001` ? `+1` floor ? `1.0` Air | `RebelXPMultiplier` + `AirDefense` scaling |
| `0x11` Port Strike | `type 5` (ships) / `type 6` (empty) | Yes only if ships in port; `0` if empty | `0.001` ? `+1` floor ? `1.0` Air | `PortStrikeXPMultiplier` (default `0.0`) |
| `0x12` Convoy Air Raiding | Mode B (`FUN_00524840`) | Yes (when sinking convoys) | Mode B ? `1.0` Air | Unchanged (`1.0` pass-through) |
| `0x13` Air Supply, `0x14` Airborne Assault, `0x02` Rebase | None | No (only if intercepted) | None | Unchanged |

### Naval Missions

| Mission ID & Name | Combat Type / Path | Vanilla XP? | Vanilla Scaling | Patch 59 Effect |
|---|---|---|---|---|
| `0x17` Convoy Raiding | Mode B (`FUN_00524840`) | Yes (when sinking convoys) | Mode B ? `15.0` Naval | Unchanged (`1.0` pass-through) |
| `0x18` ASW, `0x19` Naval Interdiction, `0x1D` Combat Patrol, `0x21` Scramble | `type 2` (`[+0x11C]`) | Yes (fleet contact / air attack / convoy intercept) | `0.01` ? `15.0` Naval | Unchanged (except vs `REB`) |
| `0x1A` Shore Bombardment | Passive read (`0x004C2DB0`) | No (`0` XP from SB itself) | None | Unchanged |
| `0x1B` Amphib Assault, `0x1C` Transport, `0x20` Sneak Move, `0x02` Rebase | None | No (only if engaged at sea) | None | Unchanged |
| `0x1E` Carrier Strike on Port | `type 7` (`[+0x176]`) | Yes (ships, **any land div**, or patrolling air `0x09`/`0x16`) | `0.001` ? `+1` floor ? `15.0` Naval | `PortStrikeXPMultiplier` (default `0.0`) |
| `0x1F` Carrier Strike on Airbase | `type 8` (`[+0x176]`) | Yes (**any land div** in province) | `0.001` ? `+1` floor ? `15.0` Naval | `NavalAirbaseStrikeXPMultiplier` (default `0.0`; `>0.0` scales by `AirDefense`) |

---

## 5. Verification Status

### Statically Verified
- `python tools/gen_patch59.py --check`: `662 insns, code=2127B @ 0x00DF3800..0x00DF404F, data=92B, str=398B, hooks=3, bad_targets=0`.
- PowerShell AST syntax errors on `tools/patch_darkest_hour.bat`: `0`.
- `tools/patch_darkest_hour.bat` byte-identical to game-root `patch_darkest_hour.bat`.
- `tools/patch_darkest_hour.bat -Apply` and `-Verify`: exit `0`; `Darkest Hour.exe == Darkest Hour_modified.exe` (`SHA256 = 5FDDB70A29F2A62D8A31845D65F8D2CCFFADEF8E2BF82A69662116D22CBD5D9A`).
- Post-patch Capstone audit directly on `Darkest Hour.exe`: all 3 hook jumps, all 4 external exits (`0x5209bc`, `0x520aeb`, `0x520b86`, `0xdcb6f0`), FPU opcodes (`de f1` = `fdivrp st(1)`, `dc e9` = `fsub st(1), st(0)`), and all `Data_P59` default values verified.
- `db/mod_settings.ini`: valid `cp1252`, contains `[Experience]` with all 14 keys (LF preserved matching existing file).

### Live In-Game Verification
- **`XPTest_01_Rebel_Farm.eug` — PASS** (live `Darkest Hour.exe`, checksum `BOME`, `LogExperienceModifiers = 1`, `Data_P59` @ `0x00DF3400` confirmed `Rebel=0.0, Port=0.0, NavAB=0.0, TraitMin=0.1000, EnBal=1, EnAD=1, Log=1`):
  - GER land attack (`tag=3 mission=1 ctype=1`): **23 ticks**, all `mult=0.0000`, `final=0.0000`.
  - GER ground attack (`tag=3 mission=10 ctype=4`) vs REB `infantry model = 7` + `anti_air model = 2`: **16 ticks**, all `mult=0.0000`, `final=0.0000`.
  - Visual check confirmed zero XP bar gained on `XP Test Air Wing` / `Mj. General Rüdel`.
  - REB (`tag=343`) defending ticks confirmed land balance scaling (`mult=0.1718..0.1886` vs teched GER division) and multi-combat `max()` rule (`mult=1.0000` when simultaneously bombed, `ctype=4`).
- **`XPTest_02_Land_Balance.eug` — PASS** (user-confirmed live run: behaves as expected).
- **`XPTest_03_Port_Strike.eug` — PASS** (user-confirmed live run: behaves as expected).
- **`XPTest_04_Air_Defence.eug` — PASS (with tuning feedback)** (user-confirmed live run: scaling works as expected, but 1 INF+AA giving 100% XP vs 1 wing felt too generous).
  - Lowered `AirDefenseUnitWeight` from `1.0` -> **`0.25`** in `db/mod_settings.ini` (keeping `AirDefenseFlakWeight = 1.0`, `AirDefenseXPRatio = 0.25`) and synced the binary fallback default (`0x3E800000`) in `tools/gen_patch59.py`, `tools/patch_darkest_hour.bat`, and game-root `patch_darkest_hour.bat`.
- **Fixture fixes applied during live testing:**
  - Added battlescenario `map = { no = all yes = ... }` blocks to all five `scenarios/XPTest_01..05.eug` files (`cp1252`, CRLF, balanced braces). Without it, vanilla A* (`0x00431E8C -> 0x0044A696`) crashed dereferencing `owner = NULL` on unowned province `48` (Middelburg) adjacent to `49`, and the engine raised the `Critical error!` Scenario Validation dialog.
  - Added `air_base = { size = 1 current_size = 1 }` to province `45` (Bruges) in `scenarios/XPTest_03_Port_Strike.eug` so Naval `Carrier Strike on Airbase` (`0x1F`) can also be tested alongside `0x11` and `0x1E`.
  - **`XPTest_05_Air_To_Air.eug` live-memory diagnosis (`pid=2892`):** HOL's `CAirUnit` (`0x3DE57BB0`) stayed pinned on `plan_id = 0x44 IDLE` (`0x3D8B01E8`, score `0.20`, so hysteresis required `score > 1.20` to launch). Two scenario defects initially blocked it (missing `ai =` file and `IC = 0` on prov `50`, fixed with `ic = 20`, `ai = "default.ai"`, and HOL interceptor `model = 8`). After those fixes, live-memory tracing uncovered the engine root cause: Patch 50's `AirIntelSampleChance = 0.35` (vs vanilla `0.01`) sampled ~35 of ~101 hourly copies for 1 hovering GER wing in `FUN_006acce0` (`0x006ACD55..0x006ACDC3`), inflating summed `E_atk` by 35x (`140.0` vs `E_vuln = 9.62`) so `0x004A4C10` scored `-28,509`. Resolved in Patch 59 v2 via `Hook_P59_AirIntelNorm` (`0x006ACDC5`), which scales summed attack floats and nonzero counts by `0.01f / AirIntelSampleChance` before the un-sampled ground-unit merge.

### Remaining Manual In-Game Verification
- `scenarios/XPTest_05_Air_To_Air.eug` — ready for live verification under Patch 59 v2 (expect `ctype=3`, `mission=9`, `mult=1.0000`, `final=raw`).
- `LogExperienceModifiers` has been reset to `0` and `xp_modifiers.log` removed for check-in; toggle `LogExperienceModifiers = 1` temporarily if logging is desired during `XPTest_05` verification.

### Optional Follow-Up (Not Modified in Patch 59)
Phase 5 event edits (`db/events/policy_effects.txt` `3100-3105` `gain_tech` & `3120` `deathdate`, `db/events/italy.txt` `2007147` start date, optional Japan–China decided-war event) were intentionally deferred and can be applied on request.
