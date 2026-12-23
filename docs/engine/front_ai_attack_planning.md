# Darkest Hour Front AI Retail Attack Planning Audit

**Target Engine**: Darkest Hour / Europa Engine (v1.05.2, 32-bit x86 PE)  
**Image Base**: `0x00400000`  
**Audit Basis**: Static disassembly of the retail `.text` routines listed below. Patches in the `.mod` section are noted only where they change a retail instruction. No binary, save, or game state was changed for this audit.

**Scope**: Retail `CFrontAI` attack planning. This covers the attack planner (`0x006860F0..0x00688C99`), the odds helper (`0x00689210`), the strength estimators used by attack planning, the related thresholds in `0x006853C0`, and the `attack` versus `support_attack` decision.

---

## 1. Direct Answer: `reinforce_odds` and Extra Attack Support

`reinforce_odds` is parsed into the front preferences block at `CFrontAIPrefs + 0x7C`, but **the retail code never reads it**. A static scan of `.text` and `.mod` found no read of this field. Changing `reinforce_odds` in an `.ai` file has no effect.

The game does not use `reinforce_odds` to add units to an attack. It uses two mechanisms:

1. **Primary planner split and support marker (`0x006876C4..0x00687876`)**  
   When the planner selects an army for a target, it can place that army or a split-off part of that army in the local support list at `[ebp - 0x120]`. At mission ordering (`0x00688111..0x0068834F`), an army in this list gets `MISSION_SUPPORT_ATTACK (4)`. An army not in this list gets `MISSION_ATTACK (1)`.

2. **Second support-attack pass (`0x006886C8..0x006889A4`)**  
   After normal target processing, the planner scans each target again. For each target that already has at least one attacker and positive defender strength, it scans adjacent friendly front provinces. For each source province, it picks idle eligible armies with `0x00688E30` and assigns `MISSION_SUPPORT_ATTACK (4)` until the accumulated division count would exceed:

   ```
   limit * max_stack + 1
   ```

   * `limit = 1` normally.
   * `limit = [0x00DC15FC]` if the last matching existing attacker from that source is in active combat (`0x0051CB20` returns true).
   * `max_stack = max(0x0050A580(0x0051C480(army)))` over existing attackers from that source and picked candidates.

This pass has no property-file odds threshold. It is capped only by the stock formula above, by eligible unit availability, and by the shared `0x00688E30` filters.

---

## 2. Execution Flow and the `+0x11E` Skip Gate

### 2.1 `CFrontAI::Execute` (`0x006811B0`)

The hourly flow is:

1. If `0x006A8720` (passive front check) returns false, call `MoveUnitsToFront` (`0x006829B0`, call site `0x00681278`).
2. Set `[front + 0x9E] = 1`.
3. Call `0x006853C0`. This is one large routine. It contains combat management, support-defense, and withdrawal logic. It does **not** call the attack planner.
4. If `[front + 0x11E] != 0` or the front is passive, skip attack planning:
   * Increment `[front + 0xF4]` (`0x00681350`).
   * If the front is not passive, call `0x00688CA0(front, &list, 1)`.
5. Otherwise:
   * Build the local unit context with `0x00689B40(front, &context)`.
   * Process it with `0x004A4720(country, &context)`.
   * If the context is non-empty and `[CAI + 0xED] != 0`, call `0x00462A50`.
   * Call the attack planner: `push 0; ecx = front; call 0x006860F0` (`0x0068132B..0x0068132E`).
   * Free the context list with `0x00527230`.

`0x006860F0` has only this one call site. Its stack argument is always `0`. A non-zero argument selects the single-province target path described in Section 5.1.

### 2.2 `+0x11E` Attack Planner Skip Flag

* Constructor `0x00680E6F` sets `[front + 0x11E] = 1`.
* `MoveUnitsToFront` resets `[front + 0x11E] = 0` at `0x00682A05`.
* At the end of `MoveUnitsToFront` (`0x0068509C..0x00685186`), the routine may set `[front + 0x11E] = 1` again.

The tail condition at `0x006850DD..0x00685186` is:

* Front province count (`front->vtable + 4`) is greater than 0.
* `[front + 0xF4] < 7`.
* `empty_idle_front_provinces / front_province_count > recklessness * 0.15`.

`empty_idle_front_provinces` is counted through `0x00689730(front, province_id)`: it returns the number of assigned, non-retreating, idle armies in the province. A province with zero such armies increments the empty count. The `0.15` constant is the double at `0x007F3AA0`.

The routine also has earlier guards before this block: a candidate-idle count must be greater than 1, `[front + 0x10C]` count must be greater than 3, and the result of `0x00527B40` on a local list must exceed `front_province_count + 5`. When all guards pass, the ratio check sets `+0x11E`.

When `+0x11E` is set, the next `Execute` tick skips the attack planner and increments `[front + 0xF4]`. `MoveUnitsToFront` clears `+0x11E` on the next tick before the planner runs again.

---

## 3. Data Structures Used by Attack Planning

### 3.1 `CFrontAI` Fields

| Offset | Meaning | Used by |
|---|---|---|
| `+0x04` | List head of friendly front province descriptors (`CFrontProv`) | Planner source loop, target scanning |
| `+0x1C` | Owning `CCountry*` | All front logic |
| `+0x9E` | Active flag | `Execute` sets to 1 |
| `+0xA4` | List head of assigned armies | Context builder, fallback army selection |
| `+0xC8` | Reserve unit `TypeId` list | Context builder (`0x00689C8C`), move logic |
| `+0xF4` | Stalemate counter (same as failed-attack counter) | Planner threshold decay, `+0x11E` gate |
| `+0x10C` | List checked in `MoveUnitsToFront` final guard | `+0x11E` gate |
| `+0x110` | List head of hostile target descriptors (`CFrontProv`) | Target list build, planner |
| `+0x11E` | Attack planner skip flag | `Execute`, `MoveUnitsToFront` |
| `+0x124` | `m_bFacingHuman` flag | Distribution mode selection; not used by attack odds helper |

### 3.2 `CFrontProv` Fields

A `CFrontProv` is a per-province front descriptor. The planner creates target descriptors from `front + 0x110` or reuses them from the front list.

| Offset | Meaning | Notes |
|---|---|---|
| `+0x04` | Province ID | Used with `0x004E9370` to get `CProvince*` |
| `+0x18` | `float` total strength estimate | Defenders: sum of unit values. Updated when enemy reinforcements are counted |
| `+0x1C` | `int` target priority score | Written during target list build; list sorted descending by this field |
| `+0x40` | `uint8` narrow target flag | Set when target has fewer than 2 friendly/allied adjacent provinces |
| `+0x41` | `uint8` adjacent narrow-target flag | Set when target touches another narrow target; used in scoring and reserve guard |
| `+0x44` | Defender list container | Head node at `+0x48`; counted with `0x00527B40`; summed by `0x006AFAF0` |
| `+0x58` | Extra list container | Used by tactical routines; not the attacker list |
| `+0x6E` | Attacker list container | Head node at `+0x72`; counted by `[container vtable + 4]`; summed by `0x006AFDB0` |
| `+0x82` | `uint8` saturated/overwhelming-odds flag | Set when `Odds + bonus >= max_attack_odds` or hardcoded `3.0`; skips final threshold check |
| `+0x84` | `int` pre-set odds bonus | Added to every planner odds check. In this binary the only static write found is zeroing at `0x006AFAC0`; see Section 10 |
| `+0x8C` | `uint8` other-front neighbor flag | Set when an adjacent friendly province belongs to another active front with the same front key |
| `+0x8D` | `uint8` guard flag | Zeroed by `0x006AFA70`; not used in attack odds |

`CFrontProv` list containers `+0x44`, `+0x6E`, and `+0x58` are cleared by `0x006AFA70`. The list insertion pattern puts the head node pointer at container `+4` (`+0x48`, `+0x72`, `+0x5C`) and the count at container `+0xC`.

---

## 4. Front Property File Fields and Defaults

`CFrontAIPrefs` is addressed as `[CAI + 0x8FC]`, where `[country + 0x120]` is the `CAI` controller pointer. The constructor `0x006BDBE0` sets defaults. The parser maps the following front keys:

| Property key | Pref offset | Default | Read by attack planner / odds? |
|---|---:|---:|---|
| `enemy_reinf_days` | `+0x04` | `6` | **Yes**. Target build: `0x0068677C..0x0068678A` |
| `strength` | `+0x08` | `1.0` | No direct read in `0x00689210` or planner thresholds |
| `organisation` | `+0x0C` | `1.0` | No direct read in `0x00689210` or planner thresholds |
| `dig_in` | `+0x10` | `1.0` | Not read by `0x00689210` |
| `soft_attack` | `+0x14` | `1.0` | Not read by `0x00689210` |
| `hard_attack` | `+0x18` | `1.0` | Not read by `0x00689210` |
| `ground_defense` | `+0x1C` | `1.0` | Not read by `0x00689210` |
| `river` | `+0x20` | `1.0` | Not read by `0x00689210`; read in `MoveUnitsToFront` distribution |
| `frozen_attack` | `+0x24` | `1.0` | **Yes**. Weather case 1 in `0x00689210` |
| `snow_attack` | `+0x28` | `1.0` | **Yes**. Weather case 3 in `0x00689210` |
| `blizzard_attack` | `+0x2C` | `1.0` | **Yes**. Weather case 5 in `0x00689210` |
| `storm_attack` | `+0x30` | `1.0` | **Yes**. Weather case 4 in `0x00689210` |
| `muddy_attack` | `+0x34` | `1.0` | **Yes**. Weather case 6 in `0x00689210` |
| `largefort` | `+0x38` | `1.0` | Not read by `0x00689210` |
| `smallfort` | `+0x3C` | `1.0` | Not read by `0x00689210` |
| `occupied` | `+0x40` | `0.8` | **Yes**. Defender multiplier in `0x00689210` |
| `owned` | `+0x44` | `0.5` | **Yes**. Defender multiplier in `0x00689210` |
| `jungle_attack` | `+0x48` | `1.0` | **Yes**. Terrain case 6 in `0x00689210` |
| `mountain_attack` | `+0x4C` | `1.0` | **Yes**. Terrain case 2 |
| `swamp_attack` | `+0x50` | `1.0` | **Yes**. Terrain case 4 |
| `forest_attack` | `+0x54` | `1.0` | **Yes**. Terrain case 1 |
| `hill_attack` | `+0x58` | `1.0` | **Yes**. Terrain case 5 |
| `urban_attack` | `+0x5C` | `1.0` | **Yes**. Terrain case 7 |
| `support_defense_prop` | `+0x60` | `0.33` | Read in `0x006853C0` at `0x00685910` (mission 5 support defense) |
| `reserve_prop` | `+0x64` | `0.2` | Not read in attack planner |
| `panic_ratio_vs_ai` | `+0x68` | `3.0` | Not read in attack planner |
| `panic_ratio_vs_human` | `+0x6C` | `2.0` | Not read in attack planner |
| `base_attack_odds` | `+0x70` | `2.5` | **Yes**. Support-defense threshold and planner dynamic threshold start |
| `min_attack_odds` | `+0x74` | `1.0` | **Yes**. Planner threshold clamp and multiplier base |
| `max_attack_odds` | `+0x78` | `3.0` | **Yes**. Planner saturation checks |
| `reinforce_odds` | `+0x7C` | `1.0` | **No. Parsed but never read** |
| `withdraw_odds` | `+0x80` | `0.5` | **Yes**. Loop 1 withdraw check in `0x006853C0` |
| `recklessness` | `+0x84` | `1` | **Yes**. Planner branches and `+0x11E` gate |
| `distrib_vs_ai` | `+0x88` | `4` | Distribution only |
| `distrib_vs_human` | `+0x8C` | `4` | Distribution only |
| `front_leader_home` | `+0xC6` | `5` | Front leader election only |
| `front_leader_overseas` | `+0xCA` | `0` | Front leader election only |

`province_priorities` is stored at `+0x90..+0x9C`; `enemy_handicap` starts at `+0xA0`. These are not used by the attack planner target score.

The following property-related defaults and constants are hardcoded in the attack path:

| Value | Address / form | Use |
|---|---|---|
| `1.0` | `0x007E3374` | `1 - ...` scaling base |
| `0.0` | `0x007E3380` | Zero checks |
| `1e6` | `0x007EB018` | Odds return when defender strength is zero |
| `0.1` | `0x007E40B8` | Defender scaling per extra direction in tactical loops |
| `0.15` | double `0x007F3AC0` | `[front + 0xF4]` threshold decay per failed planning cycle |
| `0.15` | double `0x007F3AA0` | `recklessness * 0.15` in `+0x11E` gate |
| `0.7` | `0x007F3AB8` | `min_attack_odds * 0.7` when target `+0x8C` is set |
| `0.5` | `0x007E34C0` | `min_attack_odds * 0.5`; also reserve threat multiplier |
| `0.75` | `0x007E4094` | Reserve threat multiplier for `target + 0x41` case |
| `5` | immediate | Reserve desired-division cap |
| `3.0` | `0x007E384C` | Site 7 saturation threshold |
| `1.5` | double `0x007E8420` | Combat auto-retreat odds threshold |
| `5.0`, `15.0` | `0x007E3848`, `0x007E3834` | Support-defense objective checks |
| `10.0`, `2.0`, `0.1` | `0x007E4090`, `0x007F3AB0`, immediate | Support-defense objective formula |
| `24` | shift/add | Hours per day for `enemy_reinf_days` |
| `100`, `15`, `0x18704`, `0x30D40`, `1000.0`, `5.0`, `10.0`, `10.0`, `2.0` | immediates / constants | Target priority score terms |

---

## 5. Attack Planner (`0x006860F0..0x00688C99`)

### 5.1 Target List Build and Scoring

If the stack argument is non-zero, the planner creates one `CFrontProv` for that province ID and fills `+0x44` from `[prov + 0x1C2]` (province unit list). If the argument is zero (the normal `Execute` path), it scans `front + 0x110`.

The target build has these steps:

1. **Single-target flag (`[ebp - 0x2D]`)**  
   Set to 1 when a target insertion finds the target list previously empty. It means the planner has only one target. In this case the dynamic threshold is forced to `min_attack_odds`.

2. **Flags on hostile targets (`0x00686520..0x00686676`)**  
   * `+0x40`: set if fewer than 2 adjacent provinces are controlled by the front country or an ally, and the target is not sea/impassable terrain.
   * `+0x8C`: set if an adjacent friendly/allied province belongs to another active front with the same front key (`0x006A9D50`), and that front has a non-zero province count.

3. **Enemy reinforcement count (`0x0068671D..0x00686843`)**  
   For each enemy army in the target province list, the planner checks whether it is moving to the target. It calls `0x005BC744` to get travel time. If:

   ```
   travel_hours < [prefs + 0x04] * 24
   ```

   then the planner adds the moving enemy army to the target defender list and adds its strength sum to `[target + 0x18]`. Travel time equal to the limit is not included (`jle` skips).

4. **Target flags `+0x41` (`0x00686888..0x006868C1`)**  
   For each adjacent province of the target, the planner checks whether that province is another target marked `+0x40` and whether the province controller's list count at `[controller + 0x28]` is greater than 3. If yes, it sets `[target + 0x41] = 1`.

5. **Target priority score (`0x006868F9..0x006869C4`)**  
   The score is accumulated in `[ebp + 8]`:

   * `+100` for each adjacent province controlled by the front's own country (`[prov + 0x3D8] == [front + 0x1C]`).
   * `+15 * [prov + 0x19E]` (victory points).
   * `+0x18704` (`100100`) if the target province ID equals the controller's capital province ID (`[controller + 0x117DE]`).
   * `+0x30D40` (`200000`) if `target + 0x8C` is set.
   * If `target + 0x41` is set, add `1000.0` (`0x007E68C8`) before truncation.
   * `+ 0x004ED0E0(prov) * 5.0`.
   * `+ [prov + 0x1FE] * 10.0`.
   * `+ [prov + 0x202] * 10.0`.
   * `+ [prov + 0x20A] * 2.0`.
   * `+ [prov + 0x206]`.

   Float additions pass through `0x007A5EEC` (float-to-int conversion) and the result is stored as an integer in `target + 0x1C`.

6. **Drop check (`0x006869C1..0x006869CF`)**  
   If `0x004E9500(targetProv, frontCountry)` returns non-zero, the target is not inserted.

7. **Sort order (`0x006869D7..0x00686A26`)**  
   Targets are inserted into `[ebp - 0x98]` in descending `target + 0x1C` order.

### 5.2 Dynamic Attack Threshold (`[ebp - 0x64]`)

Calculated once per target at `0x00686B0A..0x00686B64`:

```
threshold = prefs.base_attack_odds
threshold = threshold - front[+0xF4] * 0.15
if single_target_flag:
    threshold = prefs.min_attack_odds
if threshold < prefs.min_attack_odds:
    threshold = prefs.min_attack_odds
if target[+0x8C] != 0:
    threshold = prefs.min_attack_odds * 0.7
if [ebp - 0x3D] != 0:
    threshold = prefs.min_attack_odds * 0.5
```

`[ebp - 0x3D]` is set at `0x00686208` as `sete` of `0x0049EE30(country, first_front_province)`. Thus it is `1` when `0x0049EE30` returns 0. That condition halves the final threshold.

The last two tests override earlier values in order: target `+0x8C` sets `min * 0.7`, then `[ebp - 0x3D]` sets `min * 0.5` if it is non-zero.

### 5.3 Stalemate Counter `+0xF4`

* `[front + 0xF4]` decays the dynamic threshold by `0.15` per increment, clamped by `min_attack_odds`.
* The planner increments `[front + 0xF4]` at `0x006889FB` when `[ebp - 0x45] == 0` at the end of the target loop.
* The planner resets `[front + 0xF4] = 0` at `0x00688A03` when `[ebp - 0x45] != 0`.
* `[ebp - 0x45]` is set to 1 at `0x00688094` when a target passes the final threshold/saturation gate and enters mission ordering.
* `Execute` also increments `+0xF4` on the skip path when `+0x11E` or passivity skips the planner.
* `MoveUnitsToFront` only sets `+0x11E` while `+0xF4 < 7`; the gate stops setting the skip flag after 7 failed cycles, so the planner runs again.

### 5.4 Source Selection and Reserve Guard

For each target, the planner builds a sorted list of adjacent friendly front provinces (`[ebp - 0x134]`, sorted by `0x0068AAC0`/list code). For each source:

1. **Existing attackers from source (`0x006870C9..0x00687142`)**  
   It scans `[target + 0x72]` and sums divisions `[army + 0x22]` for armies whose current province `[army + 0xC]` equals the source province ID. It tracks the maximum stack size through `0x0050A580(0x0051C480(army))` and records the stack limit `[0x00DC15CC]`.

2. **Other-threat reserve (`0x0068733A..0x00687467`)**  
   For each other hostile target adjacent to the source province (excluding the current target), it adds `0x00527B40(otherTarget + 0x44)` to a threat total. This total is stored in `[ebp + 8]`.

   The desired reserve divisions are:

   ```
   desired = floor(otherThreat * 0.5)
   if desired >= 5: desired = 5
   if target[+0x41] != 0 and (targetProv[+0x470] == 0 or 0x004CCB10(...) != 0):
       desired = floor(otherThreat * 0.75)
   if desired == 0 and otherThreat > 0:
       desired = 1
   ```

   The `0.5` constant is `0x007E34C0`; the `0.75` constant is `0x007E4094`. The `+0x41` branch can exceed 5 because the cap check runs before the branch.

3. **Eligible division count (`0x006875F8..0x006876C2`)**  
   It scans `[source + 0x48]` (friendly unit list) and counts units that:
   * are in the source province (`[army + 0xC] == sourceID`),
   * have movement predicate `[army + 0x22E] vtable + 8` true or mission 4,
   * are not retreating (`[army + 0x17B] == 0`),
   * are not in the skip list.

   It sums divisions into `[ebp + 8]` and increments `[ebp - 0x10]`.

4. **Pick the strongest eligible army (`0x00688E30`)**  
   Called with `(front, sourceCFrontProv, targetCFrontProv, skipList)`.

   Early reject: if `0x004E46E0(sourceProvince)` is non-zero (source province has active combat), it returns null.

   Unit filters in the source `+0x48` list:
   * `[army + 0x22E] vtable + 8` must be true.
   * `[army + 0x17B] == 0` (not retreating).
   * `[army + 0xC] == sourceID`.
   * Division count `[army + 0x22] >= 1`.
   * Skip list predicate `vtable + 0x24` must return false.
   * Target attacker list `[target + 0x6E]` predicate `vtable + 0x24` must return false (not already committed to this target).
   * `[army vtable + 0x9C]` must return true.
   * Organization ratio `0x0051A280(army)` must meet the threshold below.

   Organization threshold at `0x00688F0A..0x00688F4A`:
   * Starts at `0.66` (`0x3F28F5C3`).
   * If `target[+0x8C] != 0`, set to `0.2` (`0x3E4CCCCD`).
   * Else if `DefStr(target)` is non-zero, set to `0.2`.
   * Else keep `0.66`.

   In other words, `0.66` applies only when `target[+0x8C] == 0` and `DefStr(target) == 0`. Otherwise the unit needs at least `0.2` organization ratio (`0x0051A280`).

   It sums unit values through `[unit vtable + 0x2C]` and keeps the army with the highest total. There is also a fallback scan of `[front + 0xA4]` at `0x00688FB7..0x006891E9`.

5. **Bypass reserve guard (`0x00687556`)**  
   A local flag `bl` is set when certain priority conditions hold, such as target `+0x8C` with low defender strength or special capital/priority checks, or when no other eligible units exist. If `bl != 0` or `prefs.recklessness == 3`, the selected army bypasses the reserve calculation and is committed directly at `0x006877F0`.

### 5.5 Commit, Split, and Attack vs Support Attack

At `0x006876C4`:

* `available = [ebp + 8]` (eligible division count).
* `selected_divs = [selected + 0x22].Count()`.
* `desired = [ebp - 0x24]`.

Branches:

1. **Direct commit**: If `available - selected_divs >= desired` and `[ebp - 0x10] > 1`, jump to `0x006877F0`. The selected army is added to the target attacker list `[target + 0x6E]` and is **not** added to the support list. It will get `MISSION_ATTACK (1)`.

2. **Selected has one division, or not enough spare divisions**:
   * If `selected_divs <= 1`, jump to `0x0068782A`.
   * If splitting would leave fewer than `desired` spare divisions, also jump to `0x0068782A`.
   * At `0x0068782A`, the selected army is inserted into the support list `[ebp - 0x120]`, then added to the target attacker list at `0x006877F3`. It will get `MISSION_SUPPORT_ATTACK (4)`.

3. **Split multi-division stack**:
   * The planner calls the selected army's `vtable + 0x24` split method, builds a new army with `0x00689890`/`0x00428EE0`, and transfers divisions with `0x0045E6C0` while the selected stack still has more than one division and the new army plus spare divisions is below desired.
   * The split-off army is inserted into the support list `[ebp - 0x120]`.
   * The original selected army is added to the target attacker list.
   * The split-off army gets `MISSION_SUPPORT_ATTACK (4)`; the original gets `MISSION_ATTACK (1)`.

4. **In-combat selected branch (`0x006879A2..`)**  
   If `[ebp - 0x6D]` is non-zero (selected army in combat, set from `0x0051CB20`), the planner uses global `[0x00DC15FC]` as the stack limit instead of `1` and compares existing attacker division count against `limit * max_stack`. `[0x00DC15CC]` is the maximum stack-size limit check in the same area.

### 5.6 Mission Ordering (`0x006880DB..0x0068834F`)

For each target with a non-empty attacker list:

1. `[army + 0x14]` (unit ID) is registered in `[front + 0xC8]` if missing.
2. Membership in `[ebp - 0x120]` is checked at `0x006881C8..0x006881EE`.
3. Mission selection:
   * If the army is in `[ebp - 0x120]`: `mission = 4` (`MISSION_SUPPORT_ATTACK`), and `[ebp - 0x50] = 1`.
   * Else: `mission = 1` (`MISSION_ATTACK`). `[ebp - 0x50]` is set to 1 when `[ebp + 0xB] == 0`; `[ebp + 0xB]` is set by `setg [ebp + 0xB]` at `0x00688100` from whether the target's existing attacker list count is greater than 1. Thus the mission flag is true when the target had at most one existing attacker.
4. If the army already has `[army + 0x264] == mission` and `[army + 0x268] == target_province_id` (`0x00688200..0x00688214`), the planner does not issue a new order. It still updates mission state through `0x0042DD70`.
5. Otherwise it calls `CMission::OrderMission` (`0x0050B600`) with the same standard mission argument block used across the front AI, passing mission 1 or 4, the army, and target province ID.
6. For mission 1, it calls `0x0042DD70` at `army + 0x222` and records the army in the new-attacker list `[ebp - 0x180..]`. The count at `[ebp - 0x1C]` increments.

If the target attacker list is processed and `[ebp - 0x1C] > 1`, the planner performs an extra pass at `0x00688357..0x006884C9` using `0x0042DD70`/`0x0042E060`/`0x0042DB80` and queues an additional internal order object. This pass does not set a new mission type.

### 5.7 Second Support-Attack Pass (`0x006886C8..0x006889A4`)

For each target in `[ebp - 0x98]`:

1. Require `[target + 0x6E].Count() >= 1` (`0x006886DB..0x006886E1`).
2. Require `DefStr(target) > 0` (`0x006886EA..0x006886FA`; `0x006AFAF0` result compared to `0.0`).
3. Build a list of friendly front provinces adjacent to the target (`0x00688700..0x006887B4`).
4. For each source province:
   * Scan `[target + 0x72]` for attackers whose current province equals the source ID.
   * Sum divisions `[army + 0x22]` into `[ebp - 0x20]`.
   * Track maximum stack size `[ebp + 8]` from `0x0050A580(0x0051C480(army))`.
   * Set `in_combat` byte `bl` from `0x0051CB20(army)` for each matching attacker. **Because `mov bl, al` runs for each match, the last matching attacker controls the result.**
   * If `bl != 0`, set `limit = [0x00DC15FC]`; otherwise `limit = 1` (`0x00688844..0x00688858`).
5. Repeatedly call `0x00688E30(front, source, target, skipList)`:
   * If null, go to the next source.
   * Update `max_stack` if the picked army is larger.
   * Add its divisions to the accumulated count.
   * Compute `cap = limit * max_stack + 1`.
   * If `accumulated > cap`, stop for this source (`0x006888B8..0x006888BA`) **without** ordering this last picked army.
   * Otherwise issue `MISSION_SUPPORT_ATTACK (4)` through `0x0050B600` (`0x0068892C`), add the army to output list `[ebp - 0xF0]`, and call `0x00688E30` again.
6. Stop when no eligible army remains or the cap is exceeded.

### 5.8 Post-Pass and Exit (`0x00688A35..0x00688C99`)

* `0x00688A39` calls `0x00688CA0(front, &emptyList, 1)`.
* `0x00688A3E..0x00688AF4` scans up to 2 targets that have `[target + 0xC] > 0`, `0x004ECF60(targetProv) < 5.0` (land fort level), and attacker count > 0. It adds up to 2 target province IDs to a list.
* `0x00688B01` calls `0x00688CA0(front, &list, 0)`.
* The function returns `[ebp + 8]` and `ret 4`.

The post-pass does not issue a mission.

---

## 6. All Odds Ratios and Related Checks

### 6.1 Odds Helper `0x00689210(AttStr, DefStr, targetProv)`

Calling convention: `__thiscall` on `CFrontAI` (`ecx = front`), stack arguments `AttStr` (`float`), `DefStr` (`float`), `targetProv` (`CProvince*`), returns `float`, `ret 0xC`.

Exact formula:

```
if AttStr == 0.0: return 0.0
if DefStr == 0.0: return 1e6

# Defender multiplier from target province area/controller:
if [targetProv + 0x482].list_count == 1
   and targetProv.controller != null
   and 0x0044E1D0(targetProv.controller) == [targetProv + 0x482]:
       DefStr *= prefs.owned        # +0x44
else:
       DefStr *= prefs.occupied     # +0x40

# Attacker terrain multiplier from [targetProv + 0x254]:
# (integer switch, value - 1; default/no modifier = 1.0)
terrain 1 -> prefs.forest_attack    (+0x54)
terrain 2 -> prefs.mountain_attack  (+0x4C)
terrain 3 -> no modifier
terrain 4 -> prefs.swamp_attack     (+0x50)
terrain 5 -> prefs.hill_attack      (+0x58)
terrain 6 -> prefs.jungle_attack    (+0x48)
terrain 7 -> prefs.urban_attack     (+0x5C)
other     -> no modifier

# Attacker weather multiplier from [targetProv + 0x3AC]:
# (integer switch, value - 1; default/no modifier = 1.0)
weather 1 -> prefs.frozen_attack    (+0x24)
weather 2 -> no modifier
weather 3 -> prefs.snow_attack      (+0x28)
weather 4 -> prefs.storm_attack     (+0x30)
weather 5 -> prefs.blizzard_attack  (+0x2C)
weather 6 -> prefs.muddy_attack     (+0x34)
other     -> no modifier

return AttStr / DefStr
```

Notes:

* The terrain and weather branches are jump tables at `0x00689330` and `0x0068934C`.
* `0x0044E1D0(country)` returns the area pointer of the country's active capital province (`[capital_province + 0x482]`). The `owned`/`occupied` test therefore compares the controller's capital area with the target province's area. If the area list count is not 1, the code uses `occupied`.
* The odds helper does not read `river`, `largefort`, `smallfort`, `dig_in`, `soft_attack`, `hard_attack`, `ground_defense`, `strength`, or `organisation`.
* Larger result means the attacker is stronger.

### 6.2 Strength Estimators

| Routine | Signature / behavior |
|---|---|
| `0x006AFAF0(targetCFrontProv, flag, targetProvince?)` | **Defender strength estimator.** Iterates the target defender list (container `+0x44`, head `+0x48`). Calls `0x0051C3A0` per army. Applies envelopment/direction scaling from attacker origins in `[target + 0x72]` and global/controller modifiers. Used at all attack planner odds sites. The exact `flag` values select different scaling paths; attack planner calls use flag `0` or `1` depending on the site. |
| `0x006AFDB0(targetCFrontProv, flag)` | **Attacker strength estimator.** Iterates the target attacker list (container `+0x6E`, head `+0x72`). Calls `0x0051C3A0` per army. Checks adjacency/inside-target and connection type via `0x004E79B0`. Returns 0 if the attacker list is empty. |
| `0x0051C3A0(army, flag, ...)` | Sums per-unit combat values over the army's unit list `[army + 0x26]` using each unit's `vtable + 0x2C`; then applies army-level scaling from `[army + 0x248]` and helper `0x0076BBB0`, plus other modifiers. |
| `0x0051C480(army)` | Returns `[army + 0x14A]` if non-null, else `&army + 0x188`. Used to get the army stack descriptor for `0x0050A580`. |
| `0x0050A580(descriptor)` | Maps descriptor fields `[obj + 0x26]` and `[obj + 0x22]` to engine globals `0x00DC15CC..0x00DC15FC` and returns a stack-size limit. Used by planner and support loop to compute `max_stack`. |

Neither strength estimator reads `CFrontAIPrefs` directly. Their scaling comes from unit `vtable + 0x2C`, army/leader data, and global engine state.

### 6.3 All Ratio Comparison Sites

The helper `0x00689210` is called at eight sites in the two routines:

| # | DefStr call | AttStr call | Odds call | Context | Defender scaling | Threshold | Result |
|---:|---|---|---|---|---|---|---|
| 1 | `0x00685697` | `0x006856BB` | `0x006856C8` | `0x006853C0` active-combat withdrawal check | `DefStr * (1 - (count - 1) * 0.1)` (`0x007E40B8 = 0.1`) | `prefs.withdraw_odds` (`[CAI + 0x97C]`, stored `[esp + 0x1C]` at `0x00685437`) | If `Odds <= withdraw_odds`, scan target attacker list and call `0x0051BBD0` on qualifying armies (`0x006856D8..0x00685713`). If `Odds > withdraw_odds`, skip. |
| 2 | `0x00685AC4` | `0x00685AD0` | `0x00685ADD` | `0x006853C0` Loop 2 support-defense initial check | `DefStr * (1 - (count - 1) * 0.1)` | `prefs.base_attack_odds` (`[CAI + 0x96C]`) | Continue support-defense dispatch only while `Odds < base_attack_odds`. If `Odds >= base_attack_odds`, exit dispatch loop (`0x00685B0C`). |
| 3 | `0x00685BE4` | `0x00685BF1` | `0x00685BFE` | `0x006853C0` Loop 2 recheck after each mission 5 dispatch | Same as site 2 | `prefs.base_attack_odds` | Re-evaluates odds after adding the dispatched defenders; loops back while `Odds < base_attack_odds` and candidates remain. |
| 4 | `0x00685EF0` | `0x00685EFD` | `0x00685F0A` | `0x006853C0` inline combat auto-retreat block (`0x00685ED0..0x006860C0`) | None at this call | Hardcoded `1.5` double (`0x007E8420`) | Sets `[esp + 0x12] = 1` if `Odds > 1.5`; sets `0` if `Odds <= 1.5`. `0x00686010` (patched by Hook 14 in `.mod`) checks this flag before `StopMovement` (`0x0050BCA0` at `0x0068606C`) and `OrderRetreat` (`vtable + 0x48` at `0x0068607B`). |
| 5 | `0x00686F64` | `0x00686F93` | `0x00686F9F` | Planner: target already has attackers (`[target + 0x6E].Count() > 0`) | `DefStr * (1 - ((adjacent_count - 1) / 10))` (integer division) | `prefs.max_attack_odds` (`prefs + 0x78`) | Add `target + 0x84` to odds. If `Odds + bonus >= max_attack_odds`, add target to saturated list `[ebp - 0xAC]` and skip target (`jmp 0x00688679`). If `< max_attack_odds`, proceed to source selection. |
| 6 | `0x0068790F` | `0x0068793C` | `0x0068794A` | Planner: target has existing attackers in later selection path | `DefStr * (1 - ([ebp - 0x38] / 10))` where `[ebp - 0x38] = adjacent_count - 1` | `prefs.max_attack_odds` | Add `target + 0x84`. If `Odds + bonus >= max_attack_odds`, set `target + 0x82 = 1` (`0x00687962`). Then call `0x00688E30` to pick a further army if one exists. |
| 7 | `0x00687ED1` | `0x00687EFE` | `0x00687F0A` | Planner: conditional target flag update (`[ebp + 0xB] != 0`) | `DefStr * (1 - ([ebp - 0x38] / 10))` | Hardcoded `3.0` (`0x007E384C`) | Add `target + 0x84`. If `Odds + bonus >= 3.0`, set `target + 0x82 = 1`; else set `target + 0x82 = 0` (`0x00687F22..0x00687F2B`). |
| 8 | `0x00687FC3` | `0x00687FF0` | `0x00687FFC` | Planner: final go/no-go check before mission ordering | `DefStr * (1 - ([ebp - 0x38] / 10))` | Dynamic threshold `[ebp - 0x64]` | If `target + 0x82 != 0`, skip the odds check (`0x00687FAC`). Else add `target + 0x84`. If `Odds + bonus < threshold`, skip target (`jmp 0x0068855A`). If `>= threshold`, proceed to mission ordering and set `[ebp - 0x45] = 1`. |

### 6.4 DefStr-Only Checks (No Ratio)

| Address | Call | Condition / effect |
|---|---|---|
| `0x006874C9` | `0x006AFAF0(target, 1, targetProvince)` | Used only when `target + 0x8C != 0`. If `DefStr == 0`, sets `bl = 1` (bypass reserve guard). Also calls if `[ebp - 0x3D] != 0`. |
| `0x006886EA` | `0x006AFAF0(target, 0, targetProvince)` | Second support-attack pass guard. Requires `DefStr > 0`; if `DefStr <= 0`, skips target. |
| `0x00688F20` | `0x006AFAF0(target, 0, ...)` | Organization threshold selection inside `0x00688E30`. As described above: keep `0.66` only when target `+0x8C == 0` and `DefStr == 0`; otherwise use `0.2`. |

---

## 7. `0x006853C0`: Support Defense and Withdrawal

`0x006853C0` is one routine. Its internal block at `0x00685ED0` is not a separate function. It handles:

1. **Loop 1: combat withdrawal**
   * Iterates hostile targets in `[front + 0x110]`.
   * For target provinces with active combat (`0x004E46E0`), scans the combat side list.
   * Computes odds at site 1 against `prefs.withdraw_odds`.
   * If `Odds <= withdraw_odds`, calls `0x0051BBD0` on qualifying attacking armies.

2. **Loop 2: support defense (`MISSION_SUPPORT_DEFENCE`, mission 5)**
   * This is **not** support attack (mission 4).
   * Dispatches idle reserve armies from neighboring friendly provinces.
   * Quota uses `prefs.support_defense_prop` (`[CAI + 0x95C]`, `0x00685910`).
   * Checks odds at sites 2 and 3 against `prefs.base_attack_odds`.
   * Dispatch condition continues while `Odds < base_attack_odds` and candidates remain. If `Odds >= base_attack_odds`, it exits the dispatch loop.
   * Dispatches with `push 5` / `0x0050B600` at `0x00685BD6`.
   * Objective value `[esp + 0x40]` uses `[targetProv + 0x19E] * 0.1 + 0x00468560(country) * 10.0 + 2.0` (`0x00685C13..0x00685C45`).
   * Target defender count `[target + 0x44]` is compared against `5.0` (`0x007E3848`) and `15.0` (`0x007E3834`) at `0x00685C58` and `0x00685C8C`.
   * This loop is documented in more detail in the set-aside plan notes; it does not feed mission 4 or the attack planner's primary attacker list.

3. **Combat auto-retreat block (`0x00685ED0..0x006860C0`)**
   * Computes odds at site 4 against hardcoded `1.5`.
   * Sets flag `[esp + 0x12]` for the auto-retreat path.
   * The retail instruction at `0x00686010` checks this flag. The current `.mod` patches it (Hook 14) to skip auto-retreat when `[army + 0x264] == 5` (`MISSION_SUPPORT_DEFENCE`).

`withdraw_odds` is read only at `0x00685437` (stored in `[esp + 0x1C]`) and used only at site 1. `reinforce_odds` has no read site.

---

## 8. Summary: Which Values Are Property-Driven vs Hardcoded

### 8.1 From `.ai` `front = { ... }`

Used in attack planning:

* `enemy_reinf_days` (`+0x04`) -- enemy movement lookahead.
* `base_attack_odds` (`+0x70`) -- support-defense stop threshold; starting value for dynamic attack threshold.
* `min_attack_odds` (`+0x74`) -- lower clamp; base for `0.7x`/`0.5x` modifiers.
* `max_attack_odds` (`+0x78`) -- target saturation checks at sites 5 and 6.
* `terrain` keys (`jungle_attack` .. `urban_attack`, `+0x48..+0x5C`) -- attacker multiplier in `0x00689210`.
* `weather` keys (`frozen_attack` .. `muddy_attack`, `+0x24..+0x34`) -- attacker multiplier in `0x00689210`.
* `occupied` (`+0x40`), `owned` (`+0x44`) -- defender multiplier in `0x00689210`.
* `recklessness` (`+0x84`) -- planner reserve/bypass branches; `+0x11E` gate multiplier.
* `withdraw_odds` (`+0x80`) -- Loop 1 active-combat withdrawal only.

Parsed but not read by attack planning:

* `reinforce_odds` (`+0x7C`) -- **never read anywhere**.
* `strength`, `organisation`, `dig_in`, `soft_attack`, `hard_attack`, `ground_defense`, `river`, `largefort`, `smallfort` -- not read by `0x00689210` or the attack planner threshold logic. `river` is read in `MoveUnitsToFront` distribution. Other uses are outside this audit.
* `support_defense_prop` -- used by mission 5 support defense, not mission 4 or attack odds.
* `reserve_prop`, `panic_ratio_vs_ai`, `panic_ratio_vs_human`, `distrib_vs_ai`, `distrib_vs_human`, `province_priorities` -- outside attack planner.

### 8.2 Hardcoded in the Engine

* Dynamic threshold decay: `0.15 * [front + 0xF4]`.
* Dynamic threshold modifiers: `min_attack_odds * 0.7` and `min_attack_odds * 0.5`.
* Stalemate/skip gate: `recklessness * 15%` using hardcoded `0.15`; `[front + 0xF4] < 7`.
* Reserve threat model: `0.5`, `0.75`, cap `5`, minimum `1`.
* Defender strength reduction: `(count - 1) * 0.1` or integer `(count - 1) / 10`.
* Support-attack second-pass cap: `limit * max_stack + 1`, with `limit = 1` or `[0x00DC15FC]`.
* Target saturation fallback threshold: hardcoded `3.0` at site 7.
* Tactical auto-retreat threshold: hardcoded `1.5` at site 4.
* Target scoring constants: `100`, `15`, `100100`, `200000`, `1000.0`, `5.0`, `10.0`, `2.0`.
* Defender scaling in `0x00689210` uses approximate `1e6` when defender strength is zero and `0.0` when attacker strength is zero.

---

## 9. Corrections to Existing `docs/engine/front_ai.md` Names

The existing `front_ai.md` has stale labels for some front routines:

| Existing label | Found in this audit | Correction |
|---|---|---|
| `CFrontAI::PlanAttacks @ 0x00689780` | `0x00689780` is alignment padding (`nop`). The helper at `0x00689790` counts divisions in idle armies in a province. | The actual attack planner is `0x006860F0..0x00688C99`. |
| `0x00689C8C` "PlanAttacks skips reserve units" | `0x00689C8C` is inside `0x00689B40` (context builder), which skips `[front + 0xC8]` reserve units. | It belongs to the context builder, not the attack planner. |
| `CFrontAI::ExecuteTactical @ 0x006853C0` calls `0x00685ED0 ManageCombat` and `0x00689780 PlanAttacks` | `0x006853C0` is one function containing inline combat-management code at `0x00685ED0`. It does not call the attack planner or `0x00689780`. | `CFrontAI::Execute` calls `0x006853C0`, then builds context with `0x00689B40`, then calls planner `0x006860F0`. |
| `CFrontAI::ManageCombat @ 0x00685ED0` | `0x00685ED0` is an internal block inside `0x006853C0`, not a separate function entry. | Treat it as the inline combat-management block of `0x006853C0`. |
| `CFrontAI::ExecuteTactical` referred to at `0x006888C0..0x0068892C` in older plan notes | That range is inside the planner's second support-attack loop (`0x006886C8..0x006889A4`). | Mission 4 support-attack orders are issued there by `0x006860F0`, not by `0x006853C0`. |

---

## 10. Open Uncertainties

These points were not fully resolved by static analysis. They are marked here rather than assumed:

1. **`CFrontProv + 0x84` odds bonus**  
   The only static write found in `.text` is the zeroing store at `0x006AFAC0`. The planner only reads this field and adds it to odds. It is therefore normally `0.0` in retail runs. A non-zero writer would have to be outside the scanned code, or injected by a patch, or loaded through a path not found here.

2. **`0x00689B40` and `0x004A4720`**  
   `0x00689B40` builds the context list of eligible armies and skips `front + 0xC8` at `0x00689C8C`. `0x004A4720` processes that context. Their full interaction with mission ordering and target movement was not traced in this audit.

3. **`0x00688E30` secondary selection path**  
   The main source loop at `0x00688E73..0x00688FB7` selects from `source + 0x48`. A second path at `0x00688FB7..0x006891E9` scans `[front + 0xA4]`. The exact fallback criteria in that second path were not fully decoded. Predicate meanings for `vtable + 0x24`, `vtable + 0x9C`, and `[army + 0x22E] vtable + 8` were treated as observed boolean checks, not named game methods.

4. **Target helper semantics**  
   The exact game meanings of `0x49EE30` / `0x4EA200` (which controls `[ebp - 0x3D]` and the `min_attack_odds * 0.5` rule), `0x4ED0E0`, `0x468560`, and the province fields `+0x1FE`, `+0x202`, `+0x206`, `+0x20A` were not named from game data. Their use in the formula is confirmed; their display names are not.

5. **Global stack limits**  
   `[0x00DC15FC]` and `[0x00DC15CC]` are loaded from engine settings at `0x0078A51C` and related stores. They were not mapped to a friendly `misc.txt` key. They are not front AI property-file fields.

6. **Post-pass at `0x00688A3E..0x00688AF4`**  
   This pass builds a short list of up to 2 low-fort attacked targets and passes it to `0x00688CA0`. It does not call `OrderMission`. Its effect on unit behavior was not traced.

7. **Property keys outside attack planning**  
   Keys marked "not read by `0x00689210` or planner" may still be used in `MoveUnitsToFront`, distribution modes, combat resolution, or garrison logic. This audit only covers the attack planning and its odds calculations.
