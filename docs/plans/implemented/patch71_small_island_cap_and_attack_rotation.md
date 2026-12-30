# Patch 71: Small-Island Overseas Front Cap + Quality-Weighted Attack Selection & Wave Rotation

**Status:** Implemented (Patch 71 v6), bundled in `tools/patch_darkest_hour.bat` (must run after Patch 61, Patch 63, and Patch 70).
**Generator:** [`scw_tuning/scripts/gen_patch71.py`](../../../scw_tuning/scripts/gen_patch71.py)
**INI Config:** [`db/mod_settings.ini`](../../../db/mod_settings.ini) (`[AI]` + `[FrontAI]`)

---

## 1. Problem Overview

Two distinct late-war AI deadlocks surfaced during the 1936–1943 playthrough:

1. **Small-island overseas front deathstacks (e.g., Bismarck Archipelago `5866` Namatanai):**
   - When `strict_front_release = 0`, vanilla `CGarrisonAI::UpdateGarrisons` (`0x0068C680..0x0068CBE1`) hardcodes `area_multiplier = 1.0` on any overseas `CArea` hosting an active front and demands `2 * enemy_divs`, regardless of landmass size.
   - Combined with `JAP max_front_ratios = { ENG = 4.0 }`, both `JAP` (`43–55` divisions) and the Allies (`14–21` divisions in `1669`) bid endlessly over a single jungle chokepoint on a 5-province landmass — starving China and other continental fronts without ever being able to push past the 24-div command limit.
   - Separately, `JAP_USA.ai` had `1553 = 10.0 #Malacka` (shadowing `1353 = 2.0 #Singapore` in the same `Malacka` area, demanding 75 rear divisions) and `1302 = 10.0 #Burma` (demanding 65 rear divisions).
2. **Low-ORG mega-corps clogging attacks & stalling sieges (e.g., Tripoli `930`):**
   - `CFrontAI::SelectBestAttackingArmy` (`0x00688E30`) ranked eligible corps by **raw total combat value sum**, so 12-division Militia mega-corps always outranked 3–4 division Armor/Mot/Inf corps and filled the 24-div command limit first, forcing `0x00687de4` to trim the elite units.
   - Under Patch 63 (`AttackWithdrawCollectiveOrg = 1`), exhausted `support_attack` (`mission = 4`) and burnt-out Militia corps could not rotate out individually while combat remained winning, clogging the command limit until the whole assault collapsed collectively.

---

## 2. Solution & INI Configuration (`db/mod_settings.ini`)

### Under `[AI]` (Small-Island Overseas Front Cap)
| Key | Default | Description |
|---|---:|---|
| `EnableSmallIslandFrontCap` | `1` | `0` = vanilla, `1` = dampen & cap overseas active-front demand on small island landmasses. |
| `SmallIslandMaxProvs` | `10` | Max passable friendly landmass province count (`conn_type != 4` BFS, excludes home capital landmass) qualifying as a small island. Covers Bismarck (5–6), Guadalcanal (6), Taiwan (6), Ceylon (5), Okinawa/Iwo Jima (1), Sicily/Crete/Sardinia/Malta; excludes Luzon (14), Java (17), New Guinea (45), Britain, and all continents. |
| `SmallIslandSoftCapPerFrontProv` | `12` | Full demand allowed per active front province before dampening begins (automatically raised to `BeachheadMinReinforceDivisions` when `landmass_provs <= BeachheadMaxProvinces` for Patch 61 compatibility). |
| `SmallIslandExcessDampen` | `0.25` | Multiplier applied to excess demand above `soft_cap`: `damped = soft_cap + round((raw - soft_cap) * dampen)`. |
| `SmallIslandHardCapPerFrontProv` | `18` | Hard cap per active front province on a small island. |
| `SmallIslandMaxTotalDivs` | `30` | Absolute division cap for a single small overseas island area. |

### Under `[FrontAI]` (Quality Selection & Continuous Wave Rotation)
| Key | Default | Description |
|---|---:|---|
| `EnableAttackQualitySelection` | `1` | `0` = vanilla raw corps sum, `1` = per-div combat value × ORG multiplier × small size bonus (`1 + 0.02 * min(n, 6)`) × `0.92` tie-break for mega-corps (`> 9` divs). |
| `AttackSelectOrgWeight` | `0.65` | ORG weighting `(1 - w) + w * clamp(org_ratio, 0, 1)` inside `SelectBestAttackingArmy`. |
| `AttackReinforceMinOrgRatio` | `0.45` | Relaxed ORG entry floor in `SelectBestAttackingArmy` **only** when `target_fp->attackers != NULL` and vanilla floor is `0.66f` (`0.0` = disabled). |
| `EnableAttackWaveRotation` | `1` | `0` = off, `1` = rotate exhausted attackers out in Loop 1 after passing odds & collective ORG checks while guaranteeing `>= 1` controllable corps stays engaged (max `2` corps rotated per target per tick). |
| `AttackRotateSupportOrg` | `0.35` | Withdraw `mission = 4` (`support_attack`) corps below this ORG if an eligible fresh replacement (`>= AttackRotateMinFreshOrg`) waits in its source province. |
| `AttackRotateDirectOrg` | `0.35` | Withdraw direct-attack (`mission = 1`) corps below this ORG when a fresh replacement waits in its source province (keeping `>= 1` corps engaged). |
| `AttackRotateSpentOrg` | `0.10` | Unconditionally withdraw completely spent `mission = 4` corps below this ORG (keeping `>= 1` corps engaged). |
| `AttackRotateMinFreshOrg` | `0.50` | Minimum `avg_org_ratio` for an idle corps in the same source province to qualify as a ready fresh replacement. |
| `EnableAttackLaunchOrgGate` | `1` | `0` = off, `1` = hold contested brand-new assaults on dense defender stacks until surrounding eligible idle front divisions reach `AttackLaunchMinFrontOrg`. |
| `AttackLaunchOrgGateMinDefDivs` | `8` | Minimum enemy defending divisions required in target province before the readiness gate activates (normal 1-7 div frontline pushes are bypassed completely). |
| `AttackLaunchMinFrontOrg` | `0.72` | Required division-weighted avg ORG across surrounding eligible idle front divisions (`org >= 0.05` husk filter). Holds for ~21 stalemate days (`[this_front + 0xF4] >> 4`, since `FUN_006811b0` returns `(rand() & 1) + 1` hours = 1.5h avg / 16 ticks/day), then decays `-0.01/day` down to floor `0.45`. |

---

## 3. Binary Memory Map & Hook Sites

Placed in zero-free `.mod` space after Patch 56 (`0x00DF0800..0x00DF1FFF`, no PE resize):

| Block | VA Range | File Offset | Size |
|---|---|---|---:|
| `Data_P71` | `0x00DF0800..0x00DF086B` | `0x004AB800` | 108 B |
| `Str_P71` | `0x00DF0880..0x00DF0A38` | `0x004AB880` | 441 B |
| `Code_P71` | `0x00DF0B00..0x00DF170B` | `0x004ABB00` | 3,084 B (2,292 B free remaining before `0x00DF2000`) |

| Hook | VA / FO | Bytes | Behavior |
|---|---|---:|---|
| `Hook_P71_LoaderChain` | `0x00DEEFE8` / `0x004A9FE8` | 5 | Chains from `Loader_P70_ReadConfig` tail to `Loader_P71_ReadConfig`, then jumps to `0x00DCB6F0`. |
| `Hook_P71_SmallIslandCap` | `0x0068CB83` / `0x0028CB83` | 9 | Runs right after Patch 61 `Cave_P61_GarrisonReinforce`. Applies soft-dampened + hard cap to `nAreaLack`/`nAreaNeed` on small overseas island areas hosting active fronts. |
| `Hook_P71_SelectBestOrgFloor` | `0x00688F3A` / `0x00288F3A` | 7 | Lowers `0.66f` floor to `AttackReinforceMinOrgRatio` **only** on genuinely ongoing attacks (v3 fix: skips picks `#2..#N` of brand-new launches via `g_P71_CurTargetFP` / `g_P71_IsOngoingAttack`). |
| `Hook_P71_SelectBestScore` | `0x00688F51` / `0x00288F51` | 12 | Replaces raw sum loop with `avg_combat_val * org_mult * size_mult * blob_tiebreak`; exits to `0x00688F85`. Preserves Patch 60 hook at `0x00688F4A`. |
| `Hook_P71_WaveRotate` | `0x006856D1` / `0x002856D1` | 7 | Calls `fn_P71_RotateExhaustedAttackers(rescue_mode)` (max 2 corps/target/tick, keeping `>= 1` controllable corps engaged): on passing odds (`rescue_mode = 0`), rotates tired/spent corps normally; on failing odds (`rescue_mode = 1`, v4), attempts pre-abort rescue first (strictly requiring a fresh replacement `>= AttackRotateMinFreshOrg` in the same province) and keeps the battle alive if at least 1 corps rotated. |
| `Hook_P71_ReinforceOdds` | `0x00686FB5` / `0x00286FB5` | 6 | When a target ALREADY has active attackers (`existing_attackers > 0`) and `existing_odds < max_attack_odds`, lowers `local_68` (`[ebp-0x64]`) down to `withdraw_odds` (`[ebx+0x80]`) so fresh waves aren't discarded by `base_attack_odds` (`1.30`) at `0x00688007`. |
| `Hook_P71_SetAttackMode` | `0x00686F42` / `0x00286F42` | 8 | Records `g_P71_CurTargetFP` and `g_P71_IsOngoingAttack` (`0` = brand-new launch, `1` = ongoing reinforcement) before candidate selection. |
| `Hook_P71_LaunchOrgGate` | `0x00688019` / `0x00288019` | 8 | Post-convergence entry (v5: also covers the `[edi + 0x82]` `max_attack_odds` bypass that jumped over `0x00688007`). On brand-new launches against intact dense stacks (`def_divs >= AttackLaunchOrgGateMinDefDivs` and `def_avg_org >= 0.25`), holds launch (clearing `[edi + 0x82] = 0`) until division-weighted surrounding eligible idle front avg ORG (`org >= 0.05`) meets `AttackLaunchMinFrontOrg` for `approx_days <= 21` (`max(0, [this_front + 0xF4]) >> 4`), else `max(0.45, AttackLaunchMinFrontOrg - (approx_days - 21) * 0.01)`. |

---

## 4. Japan `.ai` Tuning

- **`ai/nations/JAP_USA.ai`:**
  - `ENG = 4.0` ? `ENG = 2.5` in `max_front_ratios` (prevents `ENG` in India/Pacific from outbidding China 3.3×).
  - Commented out `1553 = 10.0 #Malacka` (shadowed `1353 = 2.0 #Singapore` and demanded 75 rear divisions).
  - Lowered `1302 = 10.0 #Burma` ? `1302 = 1.5 #Burma` (was demanding 65 rear divisions).
- **`ai/nations/JAP.ai`, `ai/nations/JAP_Prep.ai`, `ai/nations/JAP_Prep2.ai`:**
  - Aligned `ENG = 4.0` ? `ENG = 2.5` in `max_front_ratios`.

---

## 5. Patch 71 v4 Fixes & Verified Hashes

- **`LaunchOrgGate` tick-to-day fix:** `[this_front + 0xF4]` (`local_1c[0x3d]` in `FUN_006860f0`) increments ~8 times/day (live July 15 check showed `22` barely 3 days post-launch), causing the v3 gate to collapse to `0.45` in under 3 days. v4 converts ticks to approximate days via `shr eax, 3`, holds at full `AttackLaunchMinFrontOrg` (`0.72`) for ~14 days (also preserving any user value `< 0.45`), and decays at `-0.01/day` to floor `0.45`.
- **`WaveRotate` pre-abort rescue & pocket rotation:** Pocket targets (`930`) use `mission = 1` exclusively and previously aborted straight to `0x006856D8` once `existing_odds <= withdraw_odds` before rotating tired corps out. v4 adds `rescue_mode = 1` (requiring a fresh replacement `>= AttackRotateMinFreshOrg` -- never cancels spent corps unconditionally) to keep combat alive if >= 1 corps rotates out, and raises default `AttackRotateDirectOrg` from `0.25` to `0.35`.
- **Verified SHA256:**
  - `Darkest Hour.exe` == `Darkest Hour_modified.exe`: `9CDC98861D22C211781815D1DEE22AC217C5B12DB9FE0A7DF17A8C04F7D41853`
  - `tools/patch_darkest_hour.bat` == game-root `patch_darkest_hour.bat`: `5D5B0599BEE4537BE6000D294D7144190258997D6794E6FFDB7A1F89A2ABCD21`

---

## 6. Patch 71 v5 Fix & Verified Hashes

- **Why v4 still launched on July 14:** When the high-ORG subset pushed estimated odds past `max_attack_odds (2.0)`, `FUN_006860f0` set `[edi + 0x82] = 1` and jumped from `0x00687FAC` directly to `0x00688017` -> `0x00688019`, completely bypassing `Hook_P71_LaunchOrgGate` at `0x00688007`.
- **Fix:** Moved `Hook_P71_LaunchOrgGate` to the post-convergence point `0x00688019` (restoring `0x00688007` to vanilla `d8 5d 9c df e0 f6 c4 01`), clears `[edi + 0x82] = 0` when holding a launch, and added an intact-defender check (`def_avg_org >= 0.25`) inside `fn_P71_ShouldHoldLaunchForOrg` so already-broken dense stacks are finished off immediately.
- **WaveRotate v4 live confirmation:** In the July 14-17 run, `II. Corps` (`4d` MOT, `0x3FEDBE48`) and `XIV British Corps` (`6d` INF, `0x3FFA93D0`) did rotate into combat, reducing ITA `930` strength to `107.05` (down 22% from v3's `137.88`).
- **Verified SHA256:**
  - `Darkest Hour.exe` == `Darkest Hour_modified.exe`: `1DD62DD5009F82F91AB163068ED1B8A0BFA40C23C8DA4020E3089D1979E82F2D`
  - `tools/patch_darkest_hour.bat` == game-root `patch_darkest_hour.bat`: `EADC81EB1523CEF02CD4325669AC3E3FA1792C0C1C16786BD9AA1AE7CEF60D51`

---

## 7. Patch 71 v6 Fix & Verified Hashes

- **True tick cadence from `FUN_006811b0`:** Decompiling `CFrontAI::Update` (`0x006811B0`, sole caller of `FUN_006860f0` @ `0x0068132E`) showed it returns `(rand() & 1) + 1` hours (1.5h avg = **16 ticks/day**), not 8 ticks/day. After 13 days (`July 1 -> July 14`, ~208 ticks), `shr eax, 3` computed `26` days and decayed `eff_min_org` from `0.72` down to `0.60` right as ENG hit `0.62`.
- **Fix:** Changed `shr eax, 3` -> `shr eax, 4` (exact `ticks / 16` = true days) and extended the no-decay hold from `14` to `21` days before `-0.01/day` decay to floor `0.45`.
- **Verified SHA256:**
  - `Darkest Hour.exe` == `Darkest Hour_modified.exe`: `E13156FB921681531DE86B1E2D3E1AE94EE8DA97BA95ECC1F065F5EE83B4CBBF`
  - `tools/patch_darkest_hour.bat` == game-root `patch_darkest_hour.bat`: `82242E2AC96F540F57DC0D967A2313BBECF87D51047932F83944A1EB44C95491`
