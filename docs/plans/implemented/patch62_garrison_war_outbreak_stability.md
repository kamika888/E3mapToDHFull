# Patch 62: Garrison AI War-Outbreak Stability, Priority-Aware Front Drafting & Anti-Musical-Chairs



**Status:** Implemented & Live-Verified  

**Target:** Darkest Hour v1.05.2 (`TENE`), `.mod` tail `0x00DF7000..0x00DF7BF6` (no PE resize)  

**Patched Binary SHA256:** `69CC6C3DD4669E7EC8A43FDD70A16B25E70C411AF83C8625B6E5ABB92CCBF0C4` (`Darkest Hour.exe == Darkest Hour_modified.exe`, full build Patches 1-68)  

**Generator Script:** [`scw_tuning/scripts/gen_patch62.py`](../../scw_tuning/scripts/gen_patch62.py)  

**Patcher Bat SHA256:** `C5F325FAAE6C2048FFBCA16D32621BBD2E6F8B490595631ED39095BBF1B4CA2F` (synced identically in `tools/patch_darkest_hour.bat` and game root `patch_darkest_hour.bat`)  

**Related:** [Garrison AI Architecture](../../engine/garrison_ai.md), [Patch 15/16/43](patch15-16-43_strategic_redeploy_garrison_count.md), [Patch 45](patch45_save_persisted_ai_membership.md), [Patch 47](patch47_garrison_reserves_mission.md), [Patch 60](patch60_physics_combat_odds_and_hysteresis_fixes.md), [Patch 61](patch61_beachhead_stability_and_puppet_landmasses.md)



---



## 1. Executive Summary



When war breaks out, `CGarrisonAI` stripped pre-positioned rear reserves and coastal beaches in a **3-bug chain reaction** observed across `CHI` saves `autosave.eug` (Jul 1, 1937) ? `autosave2.eug` (Jul 11) ? `autosave3.eug` (Jul 17) ? `autosave4.eug` (Aug 10):



1. **War-outbreak front drafting ignored garrison priority (`FUN_0068E930` @ `0x0068EA14`):** `CMilitaryAI::BalanceFrontsAndGarrisons` (`0x00695A00`) drafts divisions out of `CGarrisonAI` via `FUN_0068E7F0` ? `FUN_0068E930`. A copy-paste bug (`fld [edi + 0x48a]`) read the *target front province's* priority instead of the *donor province's* priority, reducing drafting to pure distance and stripping `1235 Nanjing`, the 6 North China `prio = 500` tiles, and Jiangsu/Zhejiang beaches straight into `CFrontAI`.

2. **Phantom SR pool double-counting & `FRONT` SR pollution (`0x0068CC24`, `0x0068CD03`, `0x0068CEF1`, `0x0068BDB4`):** `local_90` already contained `local_d4` (all in-transit SRs targeting the area, including `CFrontAI` SRs). Both target computation and donor checks added `local_d4` a **second time** (and incremented it per dispatched SR), inflating garrison targets by +50%..+60%. Additionally, Patch 15's `.loop_strat` (`0x00DCB417`) walked `[pCountry + 0x451C]` a second time on top of retail's `local_dc` walk.

3. **Empty-tile panic (`targetUrgency = 4.0`) & beach-to-beach musical chairs (`0x0068CF5B`):** Any empty province received `targetUrgency = 4.0` regardless of priority, letting `prio = 100` tiles strip satisfied `prio = 300` beaches from `3 ? 1` and causing same-tick reciprocal SR swaps (`1936 ? 1325`, `1248/1313 ? 6498`).

4. **No Garrison SR rate cap:** Suppressing `CAI::ShouldStrategicRedeploy` at `0x0068D547` falls through to `0x0068D684` (`FUN_006AAFF0`), forcing overland foot marches across China. Patch 62 omits any SR cap and prevents spurious reassignments **before** dispatch.



---



## 2. Final Layout & Implemented Hooks



| Blob | VA Range | File Offset | Size |

| :--- | :--- | :--- | ---: |

| `Data_P62` | `0x00DF7000..0x00DF709B` | `0x004B2000` | `156 B` |

| `Str_P62` | `0x00DF7100..0x00DF71D3` | `0x004B2100` | `212 B` |

| `Code_P62` | `0x00DF7400..0x00DF7BF5` | `0x004B2400` | `2,038 B` (`637` insns, `0` bad targets; Keystone `rel32` guard verifies all 21 external `jmp`/`call` targets) |



### Jump Table (`0x00DF7400`) & Hook Sites



| Hook | Hook VA | FO | Size | Jump Slot | Purpose |

| :--- | :--- | :--- | ---: | :--- | :--- |

| `Hook_P62_LoaderChain` | `0x00DF64E6` | `0x004B14E6` | 5 B | `0x00DF7400` | Chains from Patch 61 loader tail, reads `[GarrisonAI]` INI keys, continues to `0x00DCB6F0` |

| `Hook_P62_ReleaseUnitScore` | `0x0068EA14` | `0x0028EA14` | 12 B | `0x00DF7405` | Fixes `[EDI+0x48A]` ? `[pArmyProv+0x48A]`, reload-safe fallback, exact `rem_divs` minus `exclude_list`, strategic-vs-minor priority-scaled drafting curve |

| `Hook_P62_FixSRPoolTarget` | `0x0068CCFD` | `0x0028CCFD` | 8 B | `0x00DF740A` | Skips double-add of `local_d4` in target calculation |

| `Hook_P62_FixSRPoolDonor` | `0x0068CEEB` | `0x0028CEEB` | 8 B | `0x00DF740F` | Skips double-add of `local_d4` in donor calculation |

| `Hook_P62_FilterFrontSR` | `0x0068BDB4` | `0x0028BDB4` | 7 B | `0x00DF7414` | Skips `FRONT`-tagged (`[CDivision + 0x231] == 2`, Patch 45) SRs from `local_dc` |

| `Hook_P62_GarrisonDonorGuard` | `0x0068CF5B` | `0x0028CF5B` | 6 B | `0x00DF7419` | `cur_eff_P >= target(P)` guard (v4), `eff_target(S)` rounding-cliff fix (v4), `1.25×` same-tier Rule 4B band (v3), `fn_P62_CountOtherFriendlyLandDivs` (v3), Rules 4A/4B/4C, `GarrisonDonorMaxDeficitRatio = 0.95` |

| `Hook_P62_AuditPatch15SR` | `0x00DCB417` | `0x00486417` | 5 B | `0x00DF741E` | Skips Patch 15's duplicate `.loop_strat` walk (keeps `m_pRootGarrisonAI` loop) |

| `Hook_P62_FixWarTargetDef` | `0x0068CAC9` | `0x0028CAC9` | 6 B | `0x00DF7423` | **v5:** Skips impassable-only (`adj->type == 4`) `m_AdjAreas` links (e.g. `# China coast hack` on `1237`) and subtracts `present` (`[ebp - 0x44]`) from `FUN_00692110` war-target neighbor demand |



### Final Hook 1 Scoring Curve (`Cave_P62_ReleaseUnitScore`, v3+)



Refined across v2–v3 so minor inland tiles (`prio = 10..60`, `rem == 0`) and low-priority inland hubs (`P100` Chengchow) are drained before `prio = 300` beaches drop `2 ? 1`:



- **Tier 0 (`+0`):** `prio <= 0` AND `(flags & 0xBE) == 0` AND `mission != 6`.

- **Active-reserves gate (v3):** Clears bit `0x80` when `mission != 6` and `[pCAI + 0x2EE] <= 0` (`garrison.reserves <= 0`), because retail sets `0x80` on front-adjacent tiles even when reserves are disabled.

- **Minor interior (`(flags & 0xB8) == 0 && prio < 100.0f`):**

  - `rem_divs >= 1`: `1,000 + clamped_prio * 20` (`1,000..2,999`)

  - `rem_divs == 0`: `3,000 + clamped_prio * 40` (`3,000..6,999`)

- **Low-priority inland (`(flags & 0x08) != 0 || prio >= 100.0f`, non-strategic `< 200.0f`):**

  - `rem_divs >= 2`: `6,000 + clamped_prio * 10`

  - `rem_divs == 1`: `9,000 + clamped_prio * 10`

  - `rem_divs == 0`: `18,000 + clamped_prio * 15` (`P100`: `~19.5k`, emptied **before** a `beach 300` drops `2 ? 1` at `29.5k`)

- **High-priority strategic (`(flags & 0xB0) != 0 || prio >= 200.0f`):**

  - Generic oversized stack (`(flags & 0x08) == 0 && rem_divs >= GarrisonReleaseSurplusFloor`, **v5:** allows oversized `4+` div `reserves` stacks like `1237` to shed excess down to `GarrisonReleaseSurplusFloor` while manual `0x08` stays protected): `2,000 + clamped_prio * 2`

  - `rem_divs >= 2`: `10,000 + clamped_prio * 15` (`beach 300`: `14.5k`, `P500`: `17.5k`)

  - `rem_divs == 1`: `25,000 + clamped_prio * 15` (`beach 300`: `29.5k`, `P500`: `32.5k`)

  - `rem_divs == 0`: `45,000 + clamped_prio * 20` (`beach 300`: `51k`, `P500`: `55k`)

  - Active reserves bonus (`flags & 0x80`): `+5,000`



### Hook 4 Refinements (`Cave_P62_GarrisonDonorGuard`, v3 + v4)



- **v3 — `GarrisonDonorMaxDeficitRatio = 0.95`:** Blocks `2/2 ? 1` (`donorUrgency = 1.0 >= 0.95`) while still allowing `3/3 ? 2` (`0.50 < 0.95`).

- **v3 — `1.25×` same-tier priority band (Rule 4B):** Treats `prio(P) <= 1.25 * prio(S)` as equal tier to stop `+1 IC` tie-break raiding (`330 vs 300`).

- **v3 — `fn_P62_CountOtherFriendlyLandDivs`:** Counts friendly non-retreating land divisions (`CArmy::GetCountry` `0x00522770`, `[u + 0x176] == 0`, `IsLandUnit` `vtable+0x28`, `m_pAIController != pGarrisonAI && != 0`) into `cur_eff_P` for both Rule 4B and Rule 4C so `CGarrisonAI` sees stationary `CFrontAI` defenders on hubs like `1235`/`1238`/`1966`.

- **v4 — Fix V4-1 (`cur_eff_P >= target(P)` guard):** Rejects stripping *any* prioritized donor (`prio(S) > 0`) once target `P` already has effective friendly land divisions `>= target(P)`. Previously v3 only checked `cur_eff_P == 0` for the escape hatch, letting `1235` (Nanjing, `34` `CFrontAI` divs) pull `9` beach divisions in `p62v3_jul22.eug`.

- **v4 — Fix V4-2 (`eff_target(S)` rounding-cliff fix):** Computes `exact_target(S) = (float)[ebp - 0x8C] * [ebp - 0x12C]`. When `target(S) >= 1` and `exact_target(S) > target(S) + 0.05f` (`0x00DF7098`), uses `eff_target(S) = target(S) + 1` in both the true-surplus fast-path (`present > eff_target`, evaluated *after* Fix V4-1) and Rule 4C's `eff_donorUrgency = (eff_target - rem) / rem`. Stops momentary war-outbreak `sum_prio` dips (`exact_target = 1.2..1.49` rounding to `1`) from letting `2 > 1` bypass Hook 4 completely.



### Implementation Bugs Caught & Fixed



- **v1 crash @ `0x00DF78A5`:** `fnstsw ax` clobbered `EAX = pDonorProv` before `fcomp [eax + 0x48a]`; fixed by saving `pDonorProv` on the stack with balanced `dg_allow_pop`/`dg_reject_pop` cleanup.

- **v3 crash @ `0x0068EAB7`:** Keystone x86 relaxation emitted stale `rel32` on an absolute `jmp 0x0068EA20` after relaxing an earlier short branch; fixed by adding an `expected_ext_seq` assertion + `rel32` patch-up guard in `gen_patch62.py` verifying all 20 external `jmp`/`call` targets.



### v5 Shanghai / Coastal War-Target Fix (`autosave4.eug`, Nov 1 → Nov 8, 1937)



- **Live RAM bug fixed:** On `autosave4.eug` (`Nov 1, 1937`), `1237` (Shanghai) had `13` `CGarrisonAI` divisions pinned on `reserves` (`CArea`: `desired = 1, present = 13, deficit = +11`), and `5647` (Zhoushan) had `5` garrison + `8` front (`desired = 1, present = 13, deficit = +11`), because retail `0x0068CAE1..0x0068CAE6` wrote `FUN_00692110`'s raw war-target neighbor count into `deficit` without subtracting `present` and followed `# China coast hack` `Impassable` (`type == 4`) links from `1237` into `CHI`.

- **v5 Live RAM result (`07:00 November 8, 1937`, no crash):**

  - `1237` (Shanghai): `CArea` flipped from `deficit = +11, present = 13` → `deficit = +2, desired = 1, present = 0` (`CGarrisonAI` immediately dispersed all `13` stuck divisions).

  - `5647` (Zhoushan): `CArea` flipped from `deficit = +11, present = 13` → `deficit = 0, desired = 15, present = 15` (garrison divisions on `5647` dropped `5 → 2`).



### v6 Locked & Root-Controller Exclusion in `fn_P62_CountOtherFriendlyLandDivs` (`ITA` `autosave3.eug`, May 3, 1940)

- **Regression fixed:** `fn_P62_CountOtherFriendlyLandDivs` previously skipped only `m_pAIController == 0` and `m_pAIController == pGarrisonAI`, assuming every other non-null controller was `CFrontAI`. In live RAM, locked static coastal garrisons (e.g. Italy's `"Guarnigione della Patr."`) stay owned by `CMilitaryAI` / `m_pRootGarrisonAI` (`[pGarrisonAI + 0x3C]`). Because Fix V4-1 (`cur_eff_P >= target(P)`) runs before the true-surplus fast path, `CGarrisonAI` counted locked divisions as active defenders on `P` and refused to distribute surplus free divisions out of hubs (`515`, `368`, `919`, `534`) onto locked-garrison beaches despite Patch 43 correctly keeping `[CProvince + 0x48E] == 0`.
- **v6 change (`0x00DF7931..0x00DF79BF`, no new hooks or INI keys):** `fn_P62_CountOtherFriendlyLandDivs` now also skips `m_pAIController == [pGarrisonAI + 0x3C]` (`m_pRootGarrisonAI` / `CMilitaryAI`), retreating `[edi + 0x17B] != 0`, and locked armies (`CArmy::IsLocked` @ `0x00525720 != 0`), matching Patch 43. Added `CODE_END_LIMIT = 0x00DF7E00` and `0x00DF75B4` (`Hook_P63_LoaderChain`) assertions in `gen_patch62.py`.

---



## 3. `db/mod_settings.ini` Keys (`[GarrisonAI]`)



```ini

EnableGarrisonWarOutbreakFixes = 1

FixGarrisonReleasePriority = 1

FixGarrisonSRPoolDoubleCount = 1

EnableGarrisonDonorProtection = 1

GarrisonDonorMaxDeficitRatio = 0.95

GarrisonReleaseSurplusFloor = 3

AuditPatch15DoubleSRCount = 1

```



---



## 4. Live Verification Results (`autosave.eug`, July 1, 1937 Replay)



Replayed from `scenarios/save games/autosave.eug` (`Jul 1, 1937`, war outbreak Jul 2–3, 1937; v3/v4 runs use updated `CHI_defense.ai` with North China reserves `3751..5625 = 300`):



| Metric | `Jul 1` Base | `Unp Jul 17` | `v1 Jul 15` | `v2 Aug 1` | `v3 Jul 22` | **`v4 Jul 17`** | **`v4 Aug 1`** |

| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |

| Total `CHI` SR divisions | `0` | `60` | `41` | `35` | `25` | **`8` (`-87%`)** | `53` |

| `CGarrisonAI` (`tag=1`) SRs | `0` | `48` | `14` | `13` | `9` | **`6` (`-87.5%`)** | `19` |

| `CGarrisonAI` (`tag=1`) on land | `166` | `53` | `82` | `86` | `87` | **`86`** | `73` |

| `CFrontAI` (`tag=2`) land + SR | `47+0` | `159+12` | `151+25` | `163+22` | `161+15` | **`178+1`** | `163+32` |

| `P100` Chengchow (`18` provs, on-map) | `21` | `5` | `22` | `18` | `12` | `7` | `17` |

| N.China `P300` (`1208, 1272, 1273, 3751, 5624, 5625`) | `LOST` | `5, 3, 0, 7, 0, 1` | `2, 1, 0, 7, 0, 1` | `5, 3, 3, 11, 3, 5` | `1, 0, 0, 8, 0, 1` | `1, 0, 0, 7, 0, 1` | **`4, 3, 2, 9, 2, 2`** |

| `1235 Nanjing` (on-map) | `7` | `12` | `46` | `48` | `41` | `62` | `38` |

| Held rear/coastal beaches (`17` provs) | `17` | `17` | `17` | `16` | `17` | **`17`** | `15` |

| Beaches at **`0` divs** (on-map) | `0` | **`8`** | `1` | `0` | `0` | **`0`** | `2` (both `+2S`) |

| Beaches at **`1` div** (on-map / w/ `incGarrSR`) | `0` | `8 / 7` | `16 / 15` | `6 / 5` | `4 / 3` | **`3 / 3`** | `3 / 2` |

| Beaches at **`2` divs** (on-map) | `0` | `0` | `0` | `7` | `11` | **`12`** | `7` |

| Beaches at **`3+` divs** (on-map) | `17` | `1` | `0` | `3` | `2` | **`2`** | `3` |



### Remaining Sub-2 Beaches Explained (`p62v4_jul17.eug` & `p62v4_aug1.eug`)



- **Event `2401055` (`db/events/AI.txt`):** Removes `22200/14` from `5646` and `22000/28` from `1318` (scripted Suiyuan garrison redeployment, not `CGarrisonAI`).

- **`p62v4_jul17.eug` (`08:00 July 17, 1937`):** Zero `CGarrisonAI` SRs originated from any beach. Only `3/17` beaches were at `1`:

  - `5646`: event `2401055` deleted `22200/14`, and `168` (`GARR`) moved to `1235 ? 1273`.

  - `1317`: `41` (`GARR`) walked to `1318` on Jul 7 (after `1318` lost `22000/28` to event `2401055` and `103` to `CFrontAI`), and `32346` (`GARR`) moved to `1235`.

  - `6498`: both `42131` and `17` were drafted by `CFrontAI` (`role=2`) to defend adjacent Shanghai-sector tiles `1238`/`1236`.

- **`p62v4_aug1.eug` (`02:00 August 1, 1937`):** `10/10` rear beaches outside the active Shanghai/Hangzhou breakout (`1248, 1313, 1314, 1317, 1318, 1320, 1325, 1936, 5608, 5646`) hold **`2–3` divisions** (including `1317`, `1318`, and `5646` restored to `2`), and `6/6` North China `P300` reserves hold **`2–9` divisions**. `1217` and `6498` (`0+2S`) and `1244` (`1+1S` + 1 returning) are actively refilling after `CFrontAI` shifted to contest `JAP`/`U87`'s capture of `1236/1238/1247/2571`. Only `1245` and `1966` (directly bordering `JAP`/`U87`-held tiles) remain at `1`.

