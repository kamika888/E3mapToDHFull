# Patch 60 — Physics-Based Combat Odds, CalcOdds Crutch Bypass & Hysteresis Fixes

## Overview
Patch 60 fixes the root cause behind Communist China (`CHC`) launching repeated suicide attacks (often 1 division vs 4–13 defenders) and cancelling them in 0–5 hours on mountain provinces such as `5572` and `1269`, while preserving full backwards compatibility with legacy binaries by keeping `ai/default.ai` untouched and gating every behavior behind `[FrontAI]` INI toggles in `db/mod_settings.ini`.

## Root Causes Diagnosed
1. **Linear combat-strength distortion in `CDivision::GetCombatStrength` (`0x005005b0`):**
   - Vanilla computed strength linearly as `org * E * GDE * (100 - vuln) / 100`.
   - Doubling division count `N` scales Lanchester combat power as `N²` (`sqrt` ? `N`), whereas doubling efficiency `E` scales firepower linearly without doubling ORG pool (`sqrt` ? `sqrt(E)`). A single CHC division with `+518%` mountain attack (`~5.5×–6.2×` efficiency) was estimated as stronger than 4–6 defenders, tripping `max_attack_odds = 2.00` early-stop after 1 division.
   - Linear `* GDE` overstated CHC (`0.59`) vs CHI (`0.29`) as `2.03×` instead of actual hit-avoid survivability (`1.28×–1.58×`).
   - `(100 - vuln) / 100` erroneously docked firepower; actual combat (`FUN_004ff540`) uses `def`/`tough` only to set the vulnerable-shot threshold `V = vuln / E`.
   - Unit hardness (`softness` at `CDivision + 0x2D4`, `0..100`) was omitted from survivability.
2. **Out-of-supply / multi-front launch-odds threshold inversion (`FUN_006860f0` @ `0x00686B64`):**
   - Multi-front (`0.7 * min_attack_odds = 0.98`) and out-of-supply (`0.5 * min_attack_odds = 0.70`) reductions pushed the Go/No-Go threshold below `withdraw_odds` (`1.10` in `frontAIcautious.ai`), causing immediate launch ? cancel loops.
3. **Loop 1 mid-combat ORG cliff (`FUN_006853c0` @ `0x006856BB`):**
   - Calling `Cave_P54_Loop1SupportAtt` (`0x00DEBB3F`) with `bCheckOrg = 1` triggered abrupt mid-combat strength drops even though Loop 1 already has a dedicated `avg_org_ratio < 0.20` retreat check.

## Implementation
- Generator: [gen_patch60.py](../../../scw_tuning/scripts/gen_patch60.py) (`549` instructions, `1959 B` code, `136 B` data, `277 B` strings, `11` hooks, `0` misaligned targets)
- `.mod` layout (free zeroed space after Patch 59, no PE resize):
  - `Data_P60` @ `0x00DF4400` (`fo 0x004AF400`, 136 bytes)
  - `Str_P60` @ `0x00DF4500` (`fo 0x004AF500`, 277 bytes)
  - `Code_P60` @ `0x00DF4800..0x00DF4FA7` (`fo 0x004AF800`, 1959 bytes)
- Verified binary SHA256 (`Darkest Hour.exe` == `Darkest Hour_modified.exe`): `BDC9DFC6F63CB41152B69F3FE6CE90C7BB3B8B83BB37A8C4E2C71FFFA123C986`
- Patcher SHA256 (`tools/patch_darkest_hour.bat` == game-root copy): `26743F267A4DBA26A60EF7ADC353C93BB8C18A8682B2B406D539C0BBBEBD9A7A`

### Hooks
| Hook | VA | Bytes | Effect |
|---|---:|---:|---|
| `Hook_P60_LoaderChain` | `0x00DF3A60` | 5 | Chains off Patch 59 loader tail into `Loader_P60_ReadConfig` ? `0x00DCB6F0` |
| `Hook_P60_DivStrSave` | `0x0050066F` | 6 | Records post-cliff `org_eff` and `bIsAttack` (preserves Patch 55 `@ 0x005005DE`) |
| `Hook_P60_DivStrPhysics` | `0x00500903` | 7 | Replaces tail with `OptA` Lanchester physics + optional `AttackEffScale` (preserves Patch 40 `@ 0x00500832`) |
| `Hook_P60_CalcOddsTerrain` | `0x006892A0` | 6 | Optional skip of `ai/default.ai` terrain multipliers (preserves Patch 55 fort hook `@ 0x006892ED`) |
| `Hook_P60_CalcOddsWeather` | `0x006892F3` | 7 | Optional skip of `ai/default.ai` weather multipliers (`frozen_attack`, `snow_attack`) |
| `Hook_P60_ClampLaunchOdds` | `0x00686B64` | 12 | Clamps `[ebp-0x64] >= [ebx+0x80] + LaunchOddsWithdrawMargin` |
| `Hook_P60_Loop1NoOrgCliff` | `0x006856BB` | 5 | Overrides pushed `bCheckOrg` (`1 ? 0`) into `Cave_P54_Loop1SupportAtt` |
| `Hook_P60_AttackMinStrGate` | `0x00688F4A` | 7 | Inside `SelectBestAttackingArmy` (`FUN_00688E30`), requires `avg(cur_str / max_str) >= AttackMinStrRatio` with 6 anti-deadlock safety valves |
| `Hook_P60_FilterLoop1` | `0x00DDA070` | 7 | Patch 45 C1 override (domestic frontline tile): protects `tag == 1` only on reload/SR (`[esi+0x1F4] == 0`) or active reserves (`mission == 6`); live non-reserve border corps fall through to Patch 31 (`0x00DD8C50`) |
| `Hook_P60_FilterAllied` | `0x00DDA100` | 7 | Patch 45 C4 override (allied frontline tile): same handoff logic falling through to Patch 31/24 (`0x00DD8C80`) |
| `Hook_P60_StratRedeployPathCheck` | `0x006AC380` | 5 | Wraps `CAI::CanStratRedeploy`: when original returns `1`, validates passable friendly/allied/access land path using `CStratRedeployPathFinder` (`0x007E8C28`) + `CPath::AStarFindPath` (`0x00431220`), matching Human UI (`0x005E4480..0x005E4527` / `0x00522ED0..0x00522F34`) |

### Understrength Attack Gate Safety Valves (`Hook_P60_AttackMinStrGate`)
Vanilla `FUN_00688E30` checked only `avg_org_ratio >= 0.66` (or `0.20` for empty provinces / multi-front pockets) and had zero strength-readiness check, letting `25%`-strength full-ORG divisions attack endlessly and halt reinforcements. `Hook_P60_AttackMinStrGate` leaves defense strength untouched and includes 6 anti-deadlock valves:
1. **Null controller guard:** `[edi + 0x248] == 0` ? pass through.
2. **Army `do_not_reinforce` toggle:** `byte ptr [edi + 0x252] == 0` ? pass through.
3. **Empty province / multi-front pocket:** vanilla ORG threshold `[esp + 0x14] == 0.20f` (`0x3e4ccccd`) ? relax to `AttackMinStrRelaxedRatio`.
4. **Out-of-supply army breakout:** `!FUN_00524000(edi)` ? relax to `AttackMinStrRelaxedRatio`.
5. **Owner country cannot reinforce:** via `FUN_00522770(edi)`, if `manpower ([cc+0x39CC]) < AttackMinStrMinManpower` OR `total_IC ([cc+0x3AF8]) < 1.0` (covers `REB` and collapsed nations) ? relax to `AttackMinStrRelaxedRatio`.
6. **Non-reinforceable division flag:** `byte ptr [div + 0x162] != 0` ? counts division as `1.0` in the army average.

### `OptA` Physics Formula (`CDivision::GetCombatStrength`)
```text
E        = max(0.05, combined_efficiency)
HP       = min(org_eff, 4.0 * str) * 0.01
str_eff  = str * 0.01
ATK      = (2 * SA + HA) / 3.0
p_v      = 1.0 - min(0.99, 0.60 * gde)
p_d      = 1.0 - min(0.99, 0.90 * gde)
f_v      = clamp((vuln / E) / 15.0, 0.0, 1.0)    [or 0.50 if !DAT_00dc1749]
p_raw    = p_d + f_v * (p_v - p_d)
soft_fac = 0.35 + 0.65 * clamp(softness * 0.01, 0.0, 1.0)
p_hit    = max(0.05, p_raw * soft_fac)
return   = sqrt(HP * ATK * E * str_eff / p_hit)
```

### `[FrontAI]` INI Keys (`db/mod_settings.ini`)
| Key | Default | Description |
|---|---:|---|
| `PhysicsBasedCombatOdds` | `1` | Enable `OptA` Lanchester physics in `CDivision::GetCombatStrength` |
| `BypassCalcOddsTerrainCrutch` | `0` | Skip `ai/default.ai` terrain attack multipliers in `CalcOdds` (default `0` after A/B) |
| `BypassCalcOddsWeatherCrutch` | `0` | Skip `ai/default.ai` weather attack multipliers in `CalcOdds` (default `0` after A/B) |
| `ClampLaunchOddsAboveWithdraw` | `1` | Clamp launch Go/No-Go threshold above `withdraw_odds + margin` |
| `LaunchOddsWithdrawMargin` | `0.10` | Safety margin above `withdraw_odds` (clamped `[0.0, 10.0]`) |
| `DisableLoop1OrgCliff` | `1` | Pass `bCheckOrg = 0` to `Cave_P54_Loop1SupportAtt` |
| `AttackMinStrRatio` | `0.65` | Min `avg(cur_str / max_str)` for offensive army selection (`0.0` disables) |
| `AttackMinStrRelaxedRatio` | `0.20` | Relaxed min strength ratio when safety valves 3–5 trigger |
| `AttackMinStrMinManpower` | `5.0` | Owner manpower threshold below which valve 5 relaxes strength gate |
| `AttackEffScale` | `1.00` | Optional multiplier on attacker efficiency `E` in `Cave_P60_DivStrPhysics` (clamped `[0.25, 2.0]`) |

### `[AI]` INI Keys (`db/mod_settings.ini`)
| Key | Default | Description |
|---|---:|---|
| `RequireStratRedeployLandPath` | `1` | Require a passable friendly/allied/access land path (`CStratRedeployPathFinder` + `A*`) before AI SR is allowed (`0x006AC380`) |

### Companion `[FrontAI]` Patch 53 `NeighborOdds*` Adjustments (`db/mod_settings.ini`)
To gently dampen marginal attacks that run into instant-join support defense:
- `NeighborOddsWeightReserves`: `0.25 ? 0.40`
- `NeighborOddsWeightIdleFront`: `0.15 ? 0.25`
- `NeighborOddsWeightIdleRear`: `0.25 ? 0.35`
- `NeighborOddsGoNoGoScale`: `0.65 ? 0.75`

## Verification Results

### 1. CHC 3-Way A/B (`AutoSave_Argentina_1936_February_1.eug` ? June 1, 1936, as Argentina)
| Config | `CHC ? ALL` n | Win % | 0–1h % | 0–5h % | Med dur | `5572` (w / 0–1h) | `1269` (w / 0–1h) | `ALL ? CHC` n |
|---|---:|---:|---:|---:|---:|---|---|---:|
| `baseline_p60_off` (all `0`) | 231 | 3.5% | 31.2% | 68.8% | 3.0h | 76 (0 / 21) | 2 (2 / 0) | 14 |
| `post_p60_saves` (`bypass=1`) | 87 | 25.3% | 17.2% | 40.2% | 9.0h | 0 (—) | 7 (3 / 0) | 89 |
| **`p60_keep_crutch` (`bypass=0`, FINAL)** | **76** | **14.5%** | **13.2%** | **28.9%** | **19.0h** | **12 (2 / 2)** | **27 (8 / 0)** | **95** |

- Fixing linear `* GDE` (`2.03×` ? `1.28×–1.58×`) and linear `E` also stopped CHI from being artificially terrified of CHC (`ALL ? CHC`: `14 ? 89–95`).

### 2. SCW Benchmark (`Jul 1936 ? Sep 1939`, 0 crashes / 0 `savedebug.txt` errors)
| Batch / Run | Score | Winner / End | Flips/yr | PingPong/yr | Transit % | SD/Res % | FrontDigIn | EmptyFront % | Relocs/DivYr |
|---|---:|:---:|---:|---:|---:|---:|---:|---:|---:|
| `iter_28_spr_ai_north_r1` (pre-P60) | 92.00 | SPA / 1938_12 | 30.86 | 6.43 | 7.84% | 2.26% | 19.44 | 2.16% | 2.52 |
| `iter_28_spr_ai_north_r2` (pre-P60) | 98.00 | SPA / 1939_03 | 32.52 | 4.65 | 6.28% | 2.32% | 16.76 | 3.52% | 2.62 |
| `iter_28_spr_ai_north_r3` (pre-P60) | 93.45 | SPA / 1939_04 | 28.88 | 6.75 | 7.78% | 1.99% | 18.68 | 3.21% | 2.62 |
| `iter_31_p60_physics_r1` (`bypass=1`) | 82.25 | SPA / 1938_10 | 49.38 | 14.77 | 12.85% | 4.87% | 7.51 | 7.00% | 4.32 |
| `iter_31_p60_physics_r2` (`bypass=1`) | 94.05 | SPA / 1939_03 | 44.52 | 19.74 | 15.70% | 5.16% | 8.16 | 5.30% | 4.70 |
| **`iter_32_p60_keep_crutch_r1` (FINAL)** | **98.80** | **SPA / 1939_04** | 40.12 | 13.88 | 13.51% | 5.44% | 5.79 | 6.51% | 4.31 |
| **`iter_32_p60_keep_crutch_r2` (FINAL)** | **96.05** | **SPA / 1939_03** | 46.45 | 18.97 | 16.14% | 4.95% | 6.19 | 6.28% | 4.73 |

- **`iter_32_p60_keep_crutch` mean score: `97.42 / 100`** (`2/2 SPA` in historical window `1939_03–1939_04`), vs `94.48` for `iter_28` and `88.15` for `iter_31`.
- Combat duration breakdown (`combat_duration.csv`, 2 runs):
  - `SPA ? SPR` (`iter_32` vs `iter_28`): `~408/run` vs `~624/run`, win% **`39.3%`** vs `25.1%`, `0–1h` **`13.5%`** vs `22.6%`, median **`33.0h`** vs `12.7h`.
  - `SPR ? SPA` (`iter_32` vs `iter_28`): `~556/run` vs `~260/run`, win% **`10.5%`** vs `20.2%`, `0–1h` **`28.4%`** vs `32.8%`, median **`4.0h`** vs `2.7h`.
  - `JAP ? CHI`: win% `47.5%`, `0–1h` `16.4%`, median `23.0h`.
  - `JAP ? CHC`: win% `63.3%`, `0–1h` `11.2%`, median `50.0h`.

## Decision & Open Follow-Up
- **Chosen defaults:** `BypassCalcOddsTerrainCrutch = 0` and `BypassCalcOddsWeatherCrutch = 0` (kept toggleable in `db/mod_settings.ini`). `iter_32` beat `iter_31` on both SCW score (`97.42` vs `88.15`) and CHC combat quality (`13.2%` `0–1h` / `28.9%` `0–5h` / `19.0h` median, with real `5572` and `1269` wins).
- **Known tradeoff:** Under `PhysicsBasedCombatOdds = 1`, `SPR ? SPA` launches `~2.1×` more attacks than pre-Patch 60, raising SCW `PingPong/yr` (`~16.4` vs `~5.9`), `Transit%` (`~14.8%` vs `~7.3%`), and lowering `FrontDigIn` (`~6.0` vs `~18.3`). If desired in a follow-up, natural physics refinements to test are:
  - Accounting for DH's asymmetric night penalty (`-80%` attacker vs `-50%` defender) when evaluating odds.
  - Checking whether `sqrt` compresses `1.5×–2×` force ratios enough to make `SPR` militias overestimate attacks against entrenched `SPA` infantry.
