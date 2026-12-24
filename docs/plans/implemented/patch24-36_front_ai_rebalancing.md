# Patch 24: Configurable FrontAI Rebalancing, Opt-In Strict Front Release & Allied Front Re-Capture Guard

**Status:** Implemented (Patch 24).

## Executive Summary

**Patch 24** exposes Darkest Hour 1.05.2's hardcoded Front-vs-Garrison rebalancing thresholds in `db\mod_settings.ini`, adds an opt-in per-country `local_flag = strict_front_release` mechanism for controlled theater drawdowns (such as `JAP_Prep.ai` pulling forces off the Chinese front onto `3086` without monthly uprising / strategic-redeployment hacks), and prevents `ManageExpeditionaryForces` from immediately re-capturing released `CGarrisonAI` divisions on allied frontline provinces on the same AI tick.

All global INI defaults match unmodified vanilla behavior (`FrontReleaseRatioMultiplier = 1.2`, `FrontReleaseRatioAdditive = 1.0`, `FrontReleaseUseScale = 1`, `FrontMinGarrisonReleaseFloor = 0.75`, `FrontReinforceRatioMultiplier = 0.95`), ensuring zero unintended regressions across existing theaters.

---

## Engine Findings (Reverse-Engineered Behavior)

### 1. Front vs. Garrison Rebalancing (`CMilitaryAI::BalanceFrontsAndGarrisons`, `0x00695A00`–`0x00696EC0`)

Every AI update (`CMilitaryAI::Update` at `0x0069162B`), the engine balances `CFrontAI` allocations against `CGarrisonAI`:

1. **Effective `max_front_ratio` (`[ebp - 0x44]`)**:
   - Reads `CAI::GetMaxFrontRatio(enemy_country)` (`0x006B57F0`) if not facing human (`[CFrontAI + 0x124] == 0`), or default `max_front_ratio` (`[CAI + 0xE0]`).
   - War/peace multiplier (`0x006968A6`–`0x006968CF`): multiplies by **`1.25`** if actively at war on a human-facing front (`m_bFacingHuman != 0` or wartime flag), or by **`0.5`** on non-human fronts when another front in the theater faces a human.
2. **Vanilla `scale` initialization quirk (`[ebp - 0x34]`, `0x006966CA`–`0x00696801`)**:
   - `[ebp - 0x34]` starts at `0.0` (`0x006966CA`) and is only overwritten by `fcom` if a front's ratio is `< 0.0` (`0x006967CB`, impossible for non-negative division counts).
   - At `0x006967EC`–`0x00696801`, `scale = 1.0 - (1.0 - 0.0) * 0.5 = 0.5`. Thus `scale` is effectively stuck at **`0.5`**.
3. **Over-Strength Release Threshold (`0x00696925`–`0x00696954`, loop `0x00696A00`–`0x00696A2F`)**:
   - Front ratio is computed as:
     $$\text{current\_ratio} = \frac{\text{present\_divs}(CFrontAI)}{\max([CFrontAI + 0xFC],\; \text{front\_provs} + 2,\; 1)}$$
   - Units are released one corps at a time via `CFrontAI::ReleaseOneUnit` (`0x00688FD0`) only while:
     $$\text{current\_ratio} > \text{effective\_max\_front\_ratio} \times \text{scale} \times 1.2 + 1.0$$
   - Because of the hardcoded **`+ 1.0`** (`0x00696941`, `0x00696A1C`, `[0x007E7828] = 1.0`), low `max_front_ratios` values such as `CHI = 0.4` still have a release threshold above `1.2`, preventing `CFrontAI` from ever releasing excess divisions against large enemies.
   - **Why blindly deleting `+ 1.0` globally is unsafe**: Combined with the vanilla `scale = 0.5` quirk and war multipliers, removing `+ 1.0` lowers the release threshold on normal fronts below `1.0 * max_front_ratio` (e.g., `FRA.ai` with `GER = 0.70` drops to `~0.525`, causing France to pull units off an active German front).
4. **Front Reinforcement Threshold (`0x00696B27`–`0x00696B3A`)**:
   - Garrisons only reinforce fronts below `effective_max_front_ratio * scale * 0.95` (`[0x007F4698] = 0.95`).
5. **`min_garrison_prop` Deficit Release (`0x00696CF4`–`0x00696E22`)**:
   - When garrison ratio falls below `min_garrison_prop`, the AI pulls units from the highest-ratio front, **only** if that front's ratio exceeds **`0.75`** (`[0x007E4094] = 0.75` at `0x00696DCE`).
6. **`CFrontAI::ReleaseOneUnit` Safety Floors (`0x00688FD0`)**:
   - Always preserves at least 1 army per frontline province (`front_armies > front_provs` at `0x00696970`) and never drops an occupied frontline province below 2 idle armies (`0x00689179`), plus Patch 18 (STEM) hook `0x00689068` skips locked, moving, fighting, or evacuating armies.

### 2. Why the Legacy `JAP_Prep` Uprising + `strat_redeploy_threshold = 7` Trick Worked (and Why It Stopped)

- In `CMilitaryAI::SendReinforcementsToFront` (`0x006952F6`–`0x0069533F`):
  - Overland marches call `TargetFrontAI->AddUnit(army)` (`0x0069532C`), keeping the unit inside `CFrontAI`.
  - When `CanStratRedeploy` (`0x006AC380`) succeeds—forced by `strat_redeploy_threshold = 7` and `max_redeploying = 0.70`—`StartStrategicRedeployment` (`0x0069530D`) destroys the `CArmy` and strips its `CFrontAI` controller without registering it on the target front. On arrival (`0x00484810`), it spawns unassigned (`m_pAIController == NULL`), enters `CGarrisonAI`, and stays out of China because `CHI = 0.4` blocks reinforcement.
- **What changed on the patched binary**:
  1. Patch 15 & Patch 16 fixed the vanilla strategic-redeployment blind spot in `UpdateGarrisons`, eliminating duplicate dispatch churn that previously created artificial mainland surpluses.
  2. Patch 11 allied garrisons (`1379 = 0.6` Manchuria, `5628 = 0.6` Inner Mongolia, `1337 = 0.2`, `1343 = 0.2`), `GarrisonLandConnectedMultiplier = 1` (tripling Korea `1199 = 0.6` demand), and Japan's Home Island deficit (`home_multiplier = 2.0`) consume mainland surplus before overseas `3086`.
  3. With `1205 = 0.2` disabled, `Cave M` (`0x00DCAA93`) skips registering arriving SR units in `U87` territory into `CGarrisonAI`, allowing `ManageExpeditionaryForces` (`0x00693D50`) to pull any unit on an active `U87` front tile back into `CFrontAI`.

### 3. Why `ManageExpeditionaryForces` (`0x00693D09`–`0x00693D56`) Needs a Re-Capture Guard

- `CMilitaryAI::Update` calls `ManageExpeditionaryForces` (`0x00691632`) immediately after `BalanceFrontsAndGarrisons` (`0x0069162B`).
- When `CFrontAI::ReleaseOneUnit` releases a frontline army on allied territory (`U87`, `MAN`, `FRA`, etc.), that army is now owned by `CGarrisonAI`, is sitting on an allied province where `JAP` is front leader, and `CFrontAI::ContainsProvince` (`0x006813C0`) returns `TRUE`.
- Without a guard, `0x00693D50` immediately calls `CFrontAI->AddUnit(army)` and pulls the freshly released division right back into `CFrontAI` on the same tick.
- `Cave_P24_AlliedFrontRecaptureGuard` prevents this same-tick ping-pong whenever the army belongs to `CGarrisonAI` and the target `CFrontAI` is already at or above `effective_max_front_ratio * FrontReinforceRatioMultiplier`.

### 4. Additional Engine Findings Recorded

- **`exp_force_ratios` is unimplemented**: `0x0053114A` registers the token string only; the engine never reads per-country expeditionary ratio tables.
- **AI expeditionary grants require an active `CFront`**: Both AI paths calling `GiveExpeditionaryForce` (`0x00693CA1` in `ManageExpeditionaryForces` and `0x00696618` in front evaluation) require `CArea->pFront != NULL` (`0x00693BAA`). When `area_multiplier` stations allied troops onto British home soil (`19`), UK assumes operational control once landed/re-evaluated under active wartime conditions or front assignment, whereas troops remaining home will not export to an ally with no active front.

---

## Architecture & Memory Map (Patch 24)

Placed in `.mod` section after Patch 23 (`0x00DD6113`) starting at **`0x00DD6200`** (file offset **`0x00491200`**).

### Data Block (`0x00DD6200`–`0x00DD637F`, 384 bytes)

| VA | Type | Default | Purpose / INI Key |
|---|---|---|---|
| `0x00DD6200` | `f32` | `1.2` | `[AI] FrontReleaseRatioMultiplier` |
| `0x00DD6204` | `f32` | `1.0` | `[AI] FrontReleaseRatioAdditive` |
| `0x00DD6208` | `u32` | `1` | `[AI] FrontReleaseUseScale` (`1` = use `[ebp-0x34]`, `0` = bypass) |
| `0x00DD620C` | `f32` | `0.75` | `[AI] FrontMinGarrisonReleaseFloor` |
| `0x00DD6210` | `f32` | `0.95` | `[AI] FrontReinforceRatioMultiplier` |
| `0x00DD6214` | `f32` | `1.2` | `[AI] StrictFrontReleaseMultiplier` |
| `0x00DD6218` | `u32` | `2` | `[AI] StrictFrontReleaseMaxPerPass` (`0` = unlimited) |
| `0x00DD621C` | `u32` | `1` | `[AI] GuardAlliedFrontRecapture` (`1` = enabled, `0` = vanilla) |
| `0x00DD6220` | `f32` | `1000000.0` | Loop exit sentinel when per-pass strict release cap is hit |
| `0x00DD6224` | `f32` | `1.25` | Vanilla human-facing `max_front_ratio` multiplier |
| `0x00DD6228` | `u32` | `0` | Runtime scratch: `g_StrictReleaseCount` |
| `0x00DD622C` | `u32` | `0` | Runtime scratch: `g_IsStrictRelease` |
| `0x00DD6230` | `f32` | `0.0` | Runtime scratch: `g_RecaptureScratchFloat` |
| `0x00DD6234` | `i32` | `0` | Runtime scratch: `g_RecaptureScratchInt` |
| `0x00DD6238` | `u32` | `0` | `[AI] RoundUpSmallGarrisonRelease` |
| `0x00DD6240` | `ascii` | `"strict_front_release"` | Country `local_flags` key checked per front evaluation |
| `0x00DD6360` | `ascii` | `"RoundUpSmallGarrisonRelease"` | INI key |

### Main Code Block (`0x00DD6380`–`0x00DD6636`, 694 bytes)

- `0x00DD6380` (`fn_P24_ReadFloatINI`): Parses float INI keys via `0x00DCAF49`.
- `0x00DD63BB` (`fn_P24_ReadIntINI`): Parses unsigned integer INI keys.
- `0x00DD6408` (`Cave_P24_Init`): Chained from Patch 22's INI loader exit (`0x00DD5BD8` -> `0x00DCB0C0`).
- `0x00DD648D` (`fn_P24_ComputeReleaseThreshold`): Evaluates strict mode (`effective_max_front_ratio * StrictFrontReleaseMultiplier`) vs. global mode (`effective_max_front_ratio * [scale] * FrontReleaseRatioMultiplier + FrontReleaseRatioAdditive`).
- `0x00DD64B9` (`Cave_P24_ReleaseEntry`): Checks country `local_flag = strict_front_release` via Patch 21's `fn_GetLocalFlag` (`0x00DD5040`), resets `g_StrictReleaseCount = 0`, computes threshold, resumes at `0x00696947`.
- `0x00DD64F8` (`Cave_P24_ReleaseLoop`): Increments `g_StrictReleaseCount`; when in strict mode and `StrictFrontReleaseMaxPerPass > 0` is reached, loads `1000000.0` to exit the release loop cleanly at `0x00696A22`.
- `0x00DD6530` (`Cave_P24_AlliedFrontRecaptureGuard`): If the army is currently in `CGarrisonAI` (`IsGarrisonAI()` vtable `+0x100`), computes the target front's ratio and `effective_max_front_ratio * FrontReinforceRatioMultiplier`; if `current_ratio >= reinforce_threshold`, jumps to `0x00693CBD` (`Cave I` repatriation / garrison retention) instead of re-attaching at `0x00693D50`.

### Extension Caves (`0x00DD66A4`–`0x00DD66F3`)

- `0x00DD66A4` (`Cave_P24_ReadRoundUpINI`): Reads `[AI] RoundUpSmallGarrisonRelease` after the existing Patch 24 settings and continues the INI chain to Patch 25.
- `0x00DD66C0` (`Cave_P24_RoundUpSmallGarrisonRelease`): When enabled, inspects the x87 release amount before `__ftol`; if it is strictly between `0` and `1`, returns `1` instead of the truncated `0`. Negative, zero, and amounts at least `1` retain the original conversion behavior.

### Hook Sites

| Hook | Address (VA / File Offset) | Size | Description |
|---|---|---|---|
| **INI Chain Hook** | `0x00DD5BD8` / `0x00490BD8` | 5B | `jmp Cave_P24_Init` (chains to `0x00DCB0C0`) |
| **Patch 25 INI Handoff** | `0x00DD6488` / `0x00491488` | 5B | `jmp Cave_P24_ReadRoundUpINI`, then resumes at the Patch 25 initializer (`0x00DD6800`) |
| **Hook A** | `0x00696935` / `0x00296935` | 18B | `jmp Cave_P24_ReleaseEntry` + 13 NOPs |
| **Hook B** | `0x00696A10` / `0x00296A10` | 18B | `jmp Cave_P24_ReleaseLoop` + 13 NOPs |
| **Hook C** | `0x00696DCE` / `0x00296DCE` | 6B | `fcomp dword ptr [0x00DD620C]` (`FrontMinGarrisonReleaseFloor`) |
| **Hook D** | `0x00693D37` / `0x00293D37` | 8B | `jmp Cave_P24_AlliedFrontRecaptureGuard` + 3 NOPs |
| **Hook E** | `0x00696B2D` / `0x00296B2D` | 6B | `fmul dword ptr [0x00DD6210]` (`FrontReinforceRatioMultiplier`) |
| **Hook F** | `0x00696B6D` / `0x00296B6D` | 5B | Routes the garrison release conversion through the opt-in positive-fraction round-up cave |

---

## Script Usage (DHFScript Opt-In)

To allow a nation's `CFrontAI` to gradually draw down excess divisions down to `max_front_ratios * StrictFrontReleaseMultiplier` (at up to `StrictFrontReleaseMaxPerPass` corps per front per pass) while keeping `GuardAlliedFrontRecapture = 1` active:

```dhfscript
# Enable during war preparation (e.g., alongside loading JAP_prep.ai)
command = { type = local_setflag which = strict_front_release }

# Clear when full-scale war resumes
command = { type = local_clrflag which = strict_front_release }
```

*(Note: for overseas staging such as `3086 = 130.00`, ensure `JAP_Prep.ai`'s `home_multiplier` and mainland `area_multiplier` values do not consume all freed divisions before overseas staging receives them.)*

---

## Verification

- Patched `Darkest Hour_modified.exe` SHA256: `6DA86834F48CD9FF7E8B1C0E1252B0C7B93B52E58F718AB14F83B90EEC9B50C2`
- Verified via `tools\patch_darkest_hour.bat -Verify` (all 24 patch signatures passing; `tools\patch_darkest_hour.bat` and root `patch_darkest_hour.bat` synced byte-identical).
