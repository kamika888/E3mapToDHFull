# Air Marshal AI Architecture & Mission Pipeline

**Target Engine**: Darkest Hour / Europa Engine (v1.05.2, 32-bit x86 PE)  
**Binary Executable**: `Darkest Hour.exe` (Image Base: `0x00400000`, Vanilla Checksum: `TENE`)  
**Key Functions**:
* `CAirMarshalPrefs::Parse` (`FUN_006c77c0`) & `CTaskForceType::Parse` (`FUN_00669270`, ctor `FUN_00667790`)
* `CAirMarshalAI::AssignTaskForces` (`FUN_0066af70` -> `FUN_0066abb0` -> `FUN_0066a980` / `FUN_0066b150` / `FUN_0066b470`)
* `CAirMarshalAI::Update` (`FUN_0066c690`)
* `CAirMarshalAI::UpdateAirbaseSafetyAndSupplyFlags` (`FUN_0066d190`)
* `CAirMarshalAI::RebuildPriorityCaches` (`FUN_0066d6c0`), `CAirMarshalAI::IsFrontlineProvince` (`FUN_0066ce80`), `FUN_0066ead0` / `FUN_0066eba0` (naval/fleet priority injectors called exclusively by `CAdmiralAI` via `FUN_00666ee0`)
* `CAirMarshalAI::SelectBestPlan` (`FUN_0066e990`) -> `CreateCombatAirMissionPlan` (`FUN_0066da10`), `CreateNonCombatAirPlan` (`FUN_0066e560`), `FilterByTaskForceType` (`FUN_00669640`)
* `CAirMissionPlan::EvaluateDesirability` (`0x00671F90`), `CAirMissionPlan::Execute` (`0x006722E0..0x006723E0`), `CAirSupremacyPlan::IssueMission` (`0x00672530`)
* `SampleProvinceAirIntel` (`FUN_006acce0`, 1% roll at `0x006ACD6A..0x006ACD7B`)
* `CAICountry::GetAirSuperiorityDesirability` (`0x006A9640`) -> `CCountry::GetAirSuperiorityDesirability` (`0x004A4C10`)
* `CAirborneAssaultPlan` (`0x00670B30` / `0x00670E80`) & `CInvasionAI` paradrop request producer (`FUN_0069db50` -> `FUN_0066d0c0`)
* `CMissionController::SetMission` (`FUN_0050b600`)

---

## 1. High-Level Architecture & Data Structures

Air Marshal AI (`CAirMarshalAI`) manages taskforce grouping, airbase safety validation, candidate target scoring, plan replacement, and mission execution for all AI-controlled air wings. Unlike Land Front AI (`CFrontAI`) or Naval AI (`CAdmiralAI`), **there is no general-purpose target province list in `ai/*.ai` files** for air missions. Instead, the Air Marshal scores in-range provinces from live intel samples, taskforce allowlists, mission desirability/loss-tolerance scalars, and a single invasion-linked priority overlay populated internally by `CInvasionAI`.

```mermaid
flowchart TD
    Tick["CAirMarshalAI::Update<br/>FUN_0066c690<br/>(Peace: 168h / War: hourly)"] --> BaseCheck["UpdateAirbaseSafetyAndSupplyFlags<br/>FUN_0066d190<br/>(Sets CAirbase + 0x45 m_bDisabled)"]
    BaseCheck --> Cache["RebuildPriorityCaches<br/>FUN_0066d6c0<br/>(Frontline table +0x2715A &<br/>Invasion tables +0x40 / +0x138C0)"]
    Cache --> TF["AssignTaskForces<br/>FUN_0066af70<br/>(Re-runs on AI timestamp or wing count change)"]
    TF --> Due{"Unit Due for<br/>Re-evaluation?"}
    Due -- No --> Exec["CAirMissionPlan::Execute<br/>0x006722E0..0x006723E0<br/>State 0 -> 1 (Rebase) -> 2 (IssueMission) -> 3 (Active)"]
    Due -- Yes --> Select["SelectBestPlan<br/>FUN_0066e990"]
    Select --> Combat["CreateCombatAirMissionPlan<br/>FUN_0066da10<br/>(Peace: 0x49, 0x53 / War: all 12)"]
    Select --> NonCombat["CreateNonCombatAirPlan<br/>FUN_0066e560<br/>(Idle 0x44, Reorg 0x46, Airborne 0x52)"]
    Combat --> Filter["FilterByTaskForceType<br/>FUN_00669640<br/>(CTaskForceType + plan_id + 0x38)"]
    NonCombat --> Filter
    Filter --> Hyst{"new_des > cur_des + 1.0f?"}
    Hyst -- Yes --> Replace["Replace Plan & Reset to State 0"]
    Hyst -- No --> Exec
    Replace --> Exec
```

### 1.1 Key Memory Layouts

| Structure / Base | Offset | Type / Size | Field / Purpose |
|---|---|---|---|
| `CAirMarshalPrefs` (`CAI + 0x24C`, where `CAI = [CCountry + 0x120]`) | `+0x04..+0x0C` | `float[3]` | `icxdayscostfactor`, `manpowercostfactor`, `destructionriskthreashold` (tokens `0x4db..0x4dd`). |
| `CAirMarshalPrefs` | `+0x10` (`CAI+0x25C`) | `float` | `airsuperioritydesirability` |
| `CAirMarshalPrefs` | `+0x14` (`CAI+0x260`) | `float` | `airsuperioritylosstolerance` |
| `CAirMarshalPrefs` | `+0x18..+0x74` | `float[]` | Desirability, loss tolerance, and efficiency floats for the remaining mission types (including `nukestrikedesirability` @ `+0x4C`, `nukestriketolerance` @ `+0x50`). |
| `CAirMarshalPrefs` | `+0x78` (`CAI+0x2C4`) | `float` | `min_mission_strength_org * 100.0` (stored `0..100`; scaled by `* 0.01` at `0x00672606` when calling `FUN_0050b600`). |
| `CAirMarshalPrefs` | `+0x80` (`CAI+0x2CC`) | Linked list | `CTaskForceType` entries (`0xBA` bytes each; parsed by `FUN_00669270`). |
| `CTaskForceType` (`0xBA` bytes) | `+0x7C..+0x8B` | `bool[16]` | Mission allowlist flags indexed directly by `plan_id + 0x38` (`0x44 IDLE -> +0x7C` ... `0x53 AIR_SUPPLY -> +0x8B`). |
| `CAirMarshalAI` (`[[CCountry + 0x13C84] + 0x6A]`) | `+0x40` | `{float mult, float add}[]` | Per-province `(mult=1.0, add=0.0)` priority overlay indexed by `prov_id * 8` for `NavalStrike` (`0x4F`). |
| `CAirMarshalAI` | `+0x138C0` | `{float mult, float add}[]` | Per-province `(mult=1.0, add=0.0)` priority overlay indexed by `prov_id * 8` for `AirSupremacy` (`0x47`). |
| `CAirMarshalAI` | `+0x2715A` | `uint32_t[]` | Per-province frontline flag array indexed by `prov_id * 4` (queried by `FUN_0066ce80`). |
| `CAirMarshalAI` | `+0x30D9E` | List | Unassigned paradrop request queue (populated via `FUN_0066d0c0`). |
| `CAirMarshalAI` | `+0x30DB0` | List | Time-windowed `CAdmiralAI` fleet `NavalStrike` priority records (`FUN_0066eba0`). |
| `CAirMarshalAI` | `+0x30DC2` | List | Time-windowed `CAdmiralAI` fleet `AirSupremacy` priority records (`FUN_0066ead0`). |
| `CAirbase` (`CCountry + 0x11848`) | `+0x08` | `int` | Airbase province ID. |
| `CAirbase` | `+0x34` / `+0x36` | `short` / `short` | Capacity (level) / air wings currently based here. |
| `CAirbase` | `+0x44` / `+0x45` | `byte` / `byte` | Under attack / disabled flag (`1` = skipped by both `FUN_0066da10` and `FUN_0066e560`). |
| `CAirUnit` (`CUnit`) | `+0x212` | `int` | Home airbase province ID. |
| `CAirUnit` | `+0x248` | `CCountry*` | Owning country pointer. |
| `CAirUnit` | `+0x260` | `CMissionController` | Embedded mission controller (`+0x264` = `m_nMissionType`: `0 = MISSION_NONE`, `9 = AIR_SUPERIORITY`, `0x16 = AIR_SCRAMBLE`). |
| `CAirUnit` | `+0x29E` | `CAirMissionPlan*` | Pending air mission plan pointer (inspected by Patch 72 before active plan to prevent multi-wing rebase stampede). |
| `CAirUnit` | `+0x2A2` | `CAirMissionPlan*` | Active air mission plan pointer (`+0xC4` = target `CProvince*`, vtable `0x007F26B4` = `AIR_SUPREMACY`). |
| `CAirMissionPlan` | `+0x0A` | `CCountry*` | Controlling country pointer. |
| `CAirMissionPlan` | `+0x8C` | `int` | Staging airbase province ID. |
| `CAirMissionPlan` | `+0xC0` | `int` | State machine state (`0 = Init`, `1 = Rebase`, `2 = IssueMission`, `3 = Active`). |
| `CAirMissionPlan` | `+0xC4` | `CProvince*` | Target province pointer. |
| `CCountry` | `+0x06` | `int` | Internal country tag ID (`0x157` = `REB`). |
| `CCountry` | `+0x37B6` | `byte` | `m_bAirScrambleUnlocked` (set by tech or `db/misc.txt` `_MISSION_AIR_SCRAMBLE_`). |
| `CProvince` (stride `0x4B2` in `[*0x00AB27B4]`) | `+0x12` | `int` | Province ID. |
| `CProvince` | `+0x1CA` | `CBuilding*` | Industry / IC building (`+0x14` = current level `float`). |
| `CProvince` | `+0x1D6` | `CBuilding*` | Anti-Air / `HOIPP_AA` (`+0x14` = current level `float`, read by `FUN_004ed1a0`). |
| `CProvince` | `+0x254` | `int` | Terrain type (`8` or `9` = sea/river). |
| `CProvince` | `+0x3D4` / `+0x3D8` | `CCountry*` | Legal owner / current controller. |
| `CProvince` | `+0x46A` | `byte` / flag | Port indicator (checked by `PortStrike` `0x4A5630`). |
| `CProvince` | `+0x482` | `int` / `short` | Supply depot province ID (checked by `AirSupply` `0x4A58A0`). |

> **Note on `min_mission_strength_org`:** The flight engine compares a wing's current organization against its **effective** max organization (after `policy_effects.csv` `MODIFIER_ORG` modifiers), *not* raw `max_organisation` from unit stats. For example, a unit with raw `max_organisation = 33.0` and an effective cap of `20.46` is considered at `84%` org when holding `17.19` org.

---

## 2. Taskforce Formation, Update Cadence, Airbase Validation & Hysteresis

### 2.1 Taskforce Assignment (`FUN_0066af70`)
* Called via `FUN_0066af70` -> `FUN_0066abb0` -> `FUN_0066b0e0` / `FUN_0066b470`.
* Re-runs whenever the AI file timestamp (`CAI + 0x2DA`) changes or the country's total air division count changes.
* `FUN_0066a980` / `FUN_0066b150` normalize `desiredratio` across all `taskforcetype` blocks so their ratios sum to `1.0`.
* `FUN_0066b470` greedily assigns each air division to the `taskforcetype` where it scores highest using that block's `*weight` fields (`rangeweight`, `airkillpowerweight`, `softkillpowerweight`, `strategickillpowerweight`, `transportcapacityweight`, etc.).

### 2.2 Main Update Cadence (`FUN_0066c690`)
* **Peacetime (`at_war == 0`):** Runs once every **168 hours (7 days)** when `(country_id + total_hours) % 0xA8 == 0`.
* **Wartime (`at_war == 1`):** Runs every hour:
  * Calls `FUN_0066d190` (airbase safety and supply validation) every tick.
  * Evaluates idle/unassigned air wings every **24 hours** when `(unit_id + total_hours) % 0x18 == 0`.
  * Re-evaluates existing active plans every:
    * **8 hours** if the current plan is `Idle (0x44)`,
    * **24 hours** if `current_plan.GetDesirability() < 10.0`,
    * **168 hours (7 days)** if `current_plan.GetDesirability() >= 10.0`,
    * **Immediately** if the wing's current airbase becomes disabled (`CAirbase + 0x45 == 1`).

### 2.3 Plan-Replacement Hysteresis (`FUN_0066c690`)
An existing plan is replaced **only** if:

$$\text{new\_plan.GetDesirability}() > \text{current\_plan.GetDesirability}() + 1.0$$

This `+1.0f` hysteresis threshold prevents flapping between similarly scored targets, but it creates a severe trap for `AirSupremacy (0x47)` when no enemy aircraft are detected: baseline `AirSupremacy` scores sit around `0.00..1.05`, meaning a stale or deadlocked plan with cached desirability `>= 0.5` can block replacement almost indefinitely (see [Section 7, Bug 1](#7-catalog-of-vanilla-air-ai-bugs--pathologies)).

### 2.4 Airbase Safety & Supply Validation (`FUN_0066d190`)
Each tick, `FUN_0066d190` sets `CAirbase + 0x45 = 1` (disabled) if **any** of the following hold:
1. Land combat progress in the airbase province exceeds `0.8`.
2. An enemy land unit is adjacent or an amphibious assault is moving into the province.
3. The province's supply depot (resolved via `FUN_004e9f80`) is **not** the homeland capital AND holds `< 10.0` supplies or `< 10.0` oil.

When `CAirbase + 0x45 == 1`, both `FUN_0066da10` (combat plans) and `FUN_0066e560` (non-combat plans) completely skip that airbase as a staging base.

### 2.5 Per-Tick Priority Cache (`FUN_0066d6c0`)
* Marks frontline provinces (`CAirMarshalAI + 0x2715A`, queried by `FUN_0066ce80`) from active fronts and invasion targets.
* Initializes two per-province `(mult = 1.0, add = 0.0)` arrays (`+0x40` for `NavalStrike`, `+0x138C0` for `AirSupremacy`).
* Populates those arrays **only** from the time-windowed lists `+0x30DB0` (`FUN_0066eba0`) and `+0x30DC2` (`FUN_0066ead0`).
* **The sole callers of `FUN_00666ee0` (`FUN_0066ead0` / `FUN_0066eba0`) are `CAdmiralAI` fleet-spotting/hunting routines** `FUN_00665470` (`0x00665597`) and `FUN_00665ec0` (`0x006660FF`) — **not** `CInvasionAI` — active for 12 days:
  * `AirSupremacy` (`+0x138C0`): `+500,000 * ships` (up to `+5,000,000 * ships` on the primary sea zone).
  * `NavalStrike` (`+0x40`): `+900,000 * ships`.
* Zero `.ai` configuration fields write to these tables.

---

## 3. Complete Catalog of All 15 Air Plans (`0x44..0x53`)

`FUN_0066e990` picks the higher-scoring plan between the best combat plan from `FUN_0066da10` and the best non-combat plan from `FUN_0066e560`. Both candidate lists are filtered strictly by `FUN_00669640` against `CTaskForceType + (plan_id + 0x38)`.

* **Peacetime (`at_war == 0`) in `FUN_0066da10`:** Only constructs `GroundAttack (0x49)` and `AirSupply (0x53)`.
* **Wartime (`at_war == 1`) in `FUN_0066da10`:** Constructs all 12 combat plans, then filters via `FUN_00669640`.
* **Candidate Scanning Loop (`FUN_0066da10`):** Iterates allied countries (skipping countries in the `CAI + 0xB8` ignore set) -> enabled airbases (`+0x45 == 0`) -> provinces within wing range (`FUN_004d11e0(range)`).
  * **Random Stride Shortcut (`0x0066E3FB`):** Advances the candidate province index by `idx += 1 + (rand() % 10)` (average stride `5.5`, skipping **~82% of in-range provinces** on every evaluation).
* **Common Combat Desirability Wrapper (`0x00671F90`):**
  1. Calls `FUN_006acce0` to sample air/ground intel: **10 samples** for `AirSupremacy (0x47)`, **1 sample** for the other 11 combat plans.
  2. Calls plan vtable `+0x220` -> `CAICountry` vtable `+0x458..+0x484`.
  3. Averages over the sample count, divides/scales by airbase load (`FUN_004d1350`, floored at `0.5`), and attenuates by rebase distance via `FUN_0066eea0` (`10000.0 / (dist + 10000.0)`).

| Plan ID | Plan Name | `CTaskForceType` Offset | Evaluator / `CAICountry` Vtable | Filters & Scoring Summary |
|---|---|---|---|---|
| `0x44` | `IDLE` | `+0x7C` | Non-combat (`0x0066f1a0`) | `0.1 / max(0.5, airbase_load) * 10000 / (dist + 10000)`. |
| `0x45` | `PEACETIME_REBASE` | `+0x7D` | Non-combat | Peacetime redistribution to active airbases. |
| `0x46` | `REORGANIZE` | `+0x7E` | Non-combat (`0x0066f6a0` / `FUN_00669c30`) | Scores positive only when wing divisions can be merged or rebalanced toward their assigned `CTaskForceType` at a common airbase. |
| `0x47` | `AIR_SUPREMACY` | `+0x7F` | `+0x458` (`0x006a9640` -> `0x004a4c10`) | No neutrality or sea-zone check; 10 intel samples; uses `airsup_des`/`airsup_tol`, `rand()%100 * 0.01`, `AA * 0.01`, and invasion table `+0x138C0`. See [Section 4](#4-how-air_superiority-chooses-targets--config-lever-audit). |
| `0x48` | `INTERDICTION` | `+0x80` | `+0x460` (`0x006a95a0` -> `0x004a4d50`) | Rejects sea/river (`terrain 8/9`) and non-enemy/empty (`FUN_00527cb0 <= 0.1`); multiplies by **`2.0x`** on frontline (`FUN_0066ce80`) and **`0.5x`** off-frontline. |
| `0x49` | `GROUND_ATTACK` | `+0x81` | `+0x45C` (`0x004a4c80`) | Rejects sea/river (`terrain 8/9`) and `<= 0.1` enemy land; uses `groundattackdesirability` / `groundattacklosstolerance`. |
| `0x4A` | `LOGISTICAL_STRIKE` | `+0x82` | `+0x464` (`0x006a95f0` -> `0x004a4e20`) | Requires enemy-controlled, `strat_atk != 0`, infra `> 0.05`; weights damaged buildings, subtracts `AA / tol`; multiplies **`10.0x`** on frontline (`0x007e4090`). |
| `0x4B` | `RUNWAY_CRATERING` | `+0x83` | `+0x468` (`0x004a4fe0`) | Targets enemy airbase infrastructure. |
| `0x4C` | `STRATEGIC_STRIKE` | `+0x84` | `+0x46C` (`0x004a5120`) | Requires global flag `0x0087b630`, enemy-controlled, `strat_atk != 0`; subtracts `AA / strategicstriketolerance`. |
| `0x4D` | `NUKE_STRIKE` | `+0x85` | `+0x470` (`0x004a52e0`) | Atomic strike targeting (see [Nuclear Strike AI](nuclear_ai.md) and Patch 17). |
| `0x4E` | `INSTALLATION_STRIKE` | `+0x86` | `+0x474` (`0x004a5450`) | Targets enemy static installations (AA, radar, etc.). |
| `0x4F` | `NAVAL_STRIKE` | `+0x87` | `+0x478` (`0x006a9680` -> `0x004a5570`) | Sea-only (`terrain 8/9` required, else `-1e6`); applies `+0x40` invasion-support table. |
| `0x50` | `PORT_STRIKE` | `+0x88` | `+0x47C` (`0x004a5630`) | Requires port (`prov + 0x46A != 0`) with enemy naval units. |
| `0x51` | `CONVOY_RAID` | `+0x89` | `+0x480` (`0x004a56e0`) | Targets sea zones for convoy raiding. |
| `0x52` | `AIRBORNE_ASSAULT` | `+0x8A` | Non-combat (`0x00670b30` / `0x00670e80`) | Strictly coupled to `CInvasionAI` paradrop requests (`+0x30D9E`). Score `100,000.0` (`110,000.0` once loaded/active). See [Section 6](#6-when-does-vanilla-ai-use-airborne_assault--air_supply). |
| `0x53` | `AIR_SUPPLY` | `+0x8B` | `+0x484` (`0x004a58a0`) | Supply drop to cut-off, low-supply friendly land pockets. See [Section 6](#6-when-does-vanilla-ai-use-airborne_assault--air_supply). |

---

## 4. How `air_superiority` Chooses Targets & Config Lever Audit

### 4.1 Exact Vanilla Formula (`0x004A4C10` + `0x006A9640`)

`CAICountry::GetAirSuperiorityDesirability` (`0x006A9640`) calls `CCountry::GetAirSuperiorityDesirability` (`0x004A4C10`) and then applies the per-province invasion priority overlay at `CAirMarshalAI + 0x138C0`:

$$\text{score}(p) = \left[ \left( E_{\text{vuln}} \cdot O_{\text{atk}} - \frac{O_{\text{vuln}} \cdot E_{\text{atk}}}{\text{airsup\_tol}} \right) \cdot \text{airsup\_des} + \frac{\text{rand}() \bmod 100}{100} + 0.01 \cdot \text{AA}(p) \right] \cdot \text{mult}[p] + \text{add}[p]$$

Where:
* `O_atk`, `O_vuln`: our air wing's attack (`[ours + 0x8]`) and vulnerability (`[ours + 0x20]`).
* `E_atk`, `E_vuln`: sampled enemy air attack (`[enemy + 0x8]`) and vulnerability (`[enemy + 0x20]`) returned by `FUN_006acce0`.
* `airsup_des` (`CAI + 0x25C`) and `airsup_tol` (`CAI + 0x260`): `airsuperioritydesirability` and `airsuperioritylosstolerance` from `ai/*.ai`.
* `AA(p)` (`FUN_004ed1a0`): returns `*(float*)(*(pProv + 0x1D6) + 0x14)` = **Anti-Air (`HOIPP_AA`) level**, *not* IC (returns `0.0` if unowned, `m_pOwner == NULL`).
* `mult[p]`, `add[p]`: invasion-support priority pair from `CAirMarshalAI + 0x138C0 + prov_id * 8` (defaults `1.0`, `0.0` outside active amphibious invasions).

### 4.2 Why Vanilla Fighters Patrol Neutral Countries & Empty Oceans

1. **Zero neutrality check & zero sea-zone check:** `0x004A4C10` never inspects `pProv->m_pController` or `pProv->terrain`. Neutral land provinces (e.g., `TUR` province `448` Central Turkey in the 1948 Arab-Israeli save, or `POR`/`FRA` in the Spanish Civil War) and empty ocean tiles are scored identically to friendly capitals.
2. **1% air-intel sampling roll (`FUN_006acce0` at `0x006ACD6A..0x006ACD7B`):** For each recorded air/combat entry in the province, `FUN_006acce0` only includes it if `rand() * 3.051851e-05 < 0.01f` (a **1% chance per entry per sample**), plus the province's static unit record at the end. Even with `AirSupremacy`'s 10 samples, a single enemy air sighting has only a $1 - 0.99^{10} \approx 9.56\%$ probability of being detected. When `E_vuln = 0`, the entire combat term collapses to `0`, leaving purely random noise (`0.00..0.99`) plus `0.01 * AA(p)`.
3. **Random province skipping:** Combined with `idx += 1 + (rand() % 10)` (`0x0066E3FB`), active raids over friendly industrial hubs are frequently never even visited or sampled.

### 4.3 Practical Modder Guide: What `.ai` Config Tweaks Actually Work?

| Lever / Config Key | Works for Air AI? | Notes |
|---|---|---|
| `taskforcetype` mission booleans (`air_superiority = yes`, `idle = yes`, `reorganize = yes`, etc.) | **Yes** | Strictly honored by `FUN_00669640` via `CTaskForceType + (plan_id + 0x38)`. |
| `taskforcetype` `desiredratio` & `*weight` fields | **Yes** | Normalized and greedily applied by `FUN_0066af70` / `FUN_0066b470`. |
| `min_mission_strength_org` | **Yes** | Stored `* 100.0` at `CAI + 0x2C4`; compared against **effective** max org. |
| `airsuperioritydesirability` / `airsuperioritylosstolerance` | **Partial** | Only affect scoring when `FUN_006acce0` actually samples enemy aircraft (`E_vuln > 0`). Cannot break ties when no enemy air is detected (`0 * des == 0`). |
| `ignore` country list (`CAI + 0xB8`) | **Yes (basing only)** | Prevents basing AI air wings in ignored allied countries inside `FUN_0066da10`. |
| `front.province_priorities` / `garrison.area_multiplier` / `admiral.target` | **No** | Completely ignored by `CAirMarshalAI`. There is **no** per-province, per-area, or per-country target priority list for air missions. |
| Commenting out `idle = yes` to unstick grounded fighters | **No** | Does not break a wing out of a deadlocked State-3 `AirSupremacy` plan (see [Section 7, Bug 1](#7-catalog-of-vanilla-air-ai-bugs--pathologies)). |

---

## 5. Does Vanilla AI Ever Use `air_scramble`?

**Yes.** Vanilla AI automatically upgrades `MISSION_AIR_SUPERIORITY (0x09)` to `MISSION_AIR_SCRAMBLE (0x16)` inside `CAirSupremacyPlan::IssueMission` (`0x00672530`, specifically `0x00672579..0x006725AB`), **if and only if BOTH conditions hold**:

1. `*(byte*)(CCountry + 0x37B6) != 0` — the `air_scramble` mission is unlocked by technology or `db/misc.txt` `_MISSION_AIR_SCRAMBLE_` (note: E3mapToDHFull starts with `_MISSION_AIR_SCRAMBLE_ = 0` until unlocked).
2. The chosen target province equals the air wing's current home base (`*(int*)(unit + 0x212) == target`) **OR** is directly adjacent to it (checked via `FUN_004e7940`).

When both conditions are met, the engine sets mission ID `0x16` (`EDI = 0x16`) with the area flag byte (`[ESP + 0x10] = 1`).

**The Catch:** Because `air_scramble` substitution happens *after* `FUN_0066da10` selects the target province via `0x004A4C10`, the neutral-country / empty-sea target bug, the 1% intel sampling roll, and the State-3 expiration deadlock still starve it in practice.

---

## 6. When Does Vanilla AI Use `airborne_assault` & `air_supply`?

### 6.1 `airborne_assault` (`0x52`, `0x00670B30` / `0x00670E80`)
Evaluated in `FUN_0066e560` (non-combat plans). An airborne assault is generated **only** when all four conditions are satisfied:
1. The taskforce allows `airborne_assault` (`CTaskForceType + 0x8A != 0`).
2. The transport air wing has transport capacity (`FUN_004ef960`).
3. A same-country paratrooper division (`FUN_0051a430`) fits and is available at the airbase.
4. An unassigned paradrop request exists in `CAirMarshalAI + 0x30D9E`.

**Crucial Limitation:** The **only** external caller of `FUN_0066d0c0` (which pushes requests into `+0x30D9E`) is `FUN_0069db50` (called by `FUN_0069e8d0` inside `CInvasionAI` amphibious invasion planning). **Vanilla AI never launches standalone land-front paradrops** — it only drops paratroopers in conjunction with amphibious invasions. When eligible, `AirborneAssault` returns a desirability of **`100,000.0`** (rising to **`110,000.0`** once loaded/active), overriding all competing missions.

### 6.2 `air_supply` (`0x53`, `0x004A58A0`)
Evaluated in `FUN_0066da10` during **both peacetime and wartime**. Targets a province only when:
* The air wing has transport capacity `>= 0.1`.
* The province is a land province controlled by the unit's own country.
* The province is cut off from the capital's supply depot (`prov + 0x482 != capital`).
* The local supply depot has low supply (`depot + 0x26C < 0.01`).
* Friendly land units are present in the province.

---

## 7. Catalog of Vanilla Air AI Bugs & Pathologies

### Bug 1 — State-3 Expired-Mission Deadlock (`0x006723AB`)
* `CAirSupremacyPlan::IssueMission` (`0x00672543`) issues a fixed **60-day** (`PUSH 0x3C`) mission and transitions the plan to `m_nState = 3` (`0x00672392`).
* In `CAirMissionPlan::Execute` (`0x006723AB..0x006723CF`), State 3 only checks mission completion and calls `FinishPlan()` (`CALL [EDX + 0xCC]`) when **`plan_id == 0x4D` (`NUKE_STRIKE`)**:
  ```asm
  006723af: CALL dword ptr [EDX + 0x1e8]   ; get plan_id
  006723b5: CMP  EAX, 0x4d                 ; NUKE_STRIKE only!
  006723b8: JNZ  0x006723cf                ; all other 11 plans skip FinishPlan()
  ```
* All 11 conventional combat air plans never retire in State 3 when their 60-day mission expires (`m_nMissionType` drops to `0`). The stale plan stays alive with its cached desirability (`~0.5..1.05`). Because `FUN_0066c690` enforces `new_des > old_des + 1.0f`, an interceptor wing whose baseline candidates only score `0.00..1.05` can **never** break free and stays permanently grounded until its airbase becomes unsafe or the war ends.
* **Observed Evidence:**
  * *1948 Arab-Israeli War (`AutoSave_Vatican_1948_September_1.eug` -> `October_1.eug`):* Israel's `Heil HaAvir HaYisraeli 1` (`loc=404`, full strength & org, `min_mission_strength_org=0.1`) stayed grounded for 28+ days after its 60-day `air_superiority -> 4163 (Iraq)` expired on Sept 3, holding a blank `mission = { task = 1 location = 1798 }`.
  * *Spanish Civil War:* Republican (`SPR`) fighter wings idle at `356` while Nationalist bombers freely struck Madrid and frontline troops.

### Bug 2 — Neutral Airspace & Empty Sea-Zone `air_superiority` (`0x004A4C10`)
* Zero check for neutral controller or sea/river terrain.
* Fighters waste 60-day patrol slots over empty oceans or get grounded targeting neutral airspace they cannot enter (observed in `scenarios/save games/autosave.eug`, Aug 13, 1948: `Heil HaAvir HaYisraeli 1` assigned to neutral `TUR` province `448` Central Turkey while `IRQ` and `EGY` bombed `404`).

### Bug 3 — 1% Air-Intel Sampling Blindness (`0x006ACD6A..0x006ACD7B`)
* `FUN_006acce0` rolls `rand() * 3.051851e-05 < 0.01f` per recorded air/combat entry per sample.
* Yields only `~9.6%` sighting probability over 10 samples (`AirSupremacy`) and `1%` for 1-sample missions, causing interceptors to miss active enemy bombers operating directly over friendly cities.

### Bug 4 — Random Province Stride Skipping (`0x0066E3FB`)
* `FUN_0066da10` increments the candidate province index by `1 + (rand() % 10)`, skipping ~82% of in-range provinces on every planning pass. (See Patch 17 in [`nuclear_ai.md`](nuclear_ai.md) for the nuclear strike context.)

### Bug 5 — Overseas Airbase Supply Catch-22 (`0x0066D190`)
* Non-capital supply depots with `< 10.0` supplies or `< 10.0` oil disable their airbase (`CAirbase + 0x45 = 1`), completely preventing staging or rebasing until manually supplied. Documented in detail in [Nuclear Strike AI](nuclear_ai.md).

### Bug 6 — Unsafe Airbase Evacuation Deadlock (`0x0066C690` & `0x0066D190`)
Aircraft stationed at an endangered airfield routinely fail to evacuate in time due to three compounding defects in `FUN_0066c690` and `FUN_0066d190`:
1. **`+1.0f` Hysteresis Still Blocks Evacuation (`0x0066CBB2..0x0066CBC1`):** When a wing's current airbase becomes unsafe (`CAirbase + 0x45 != 0`, setting `BL = 1`), `FUN_0066c690` immediately evaluates a replacement plan at a safe rear base via `FUN_0066e990`, **but still enforces `new_des > old_des + 1.0f`**. Because a safe rear base is further away (rebase distance attenuation `10000 / (dist + 10000)`) or only offers `Idle (0x44)` (`<= 0.2`), the evacuation plan almost always loses to `old_des + 1.0f` and is **deleted** (`0x0066CBE0`), stranding the wing on the doomed airfield.
2. **Pending-Plan Stalemate with Bug 1 (`0x0066CBC3..0x0066CBDE`):** Even when an evacuation plan *does* beat `old_des + 1.0f`, `FUN_0066cb0c` only stores it in the **pending** plan slot (`FUN_004ef7f0`) without aborting the active plan (`EDI`). The pending plan is only adopted in the upper loop when `current_plan->IsFinished()` returns true — which never occurs for conventional State-3 plans because of [Bug 1](#bug-1--state-3-expired-mission-deadlock-0x006723ab) (`0x006723B5`).
3. **24-Hour Adoption Delay (`0x0066C890`) & Land-Unit Presence Blind Spot (`0x0066D217`):**
   * Even after an active plan finishes, the upper loop of `FUN_0066c690` only adopts a pending plan when `(unit_id + total_hours) % 24 == 0` (`0x18`), adding up to a 24-hour delay while enemy troops advance into the province.
   * Inside `FUN_0066d190` (`0x0066D217`), the adjacent-enemy-moving-in check (`0x0066D254`) is **skipped completely** if *any* friendly land unit is present in the airbase province — even a single low-org division about to lose; in that case the airbase is only flagged unsafe once land combat progress exceeds `0.8` (`FUN_004bebe0() > 0.8`).

---

## Patch 72 — Sea-Zone Air Superiority Fix & Proactive Area-Aware Strike Cover

Implemented in `.mod` space `VA 0x00DF5000..0x00DF5FFF` (`FO 0x004B0000..0x004B0FFF`, 4,096 B, no PE resize):
* **Memory map (Part A):** `Data_P72` 68 B @ `0x00DF5000`, `Str_P72` 288 B @ `0x00DF5050`, `OwnCoverUnits` 32 B @ `0x00DF51E0`, `StrikeAreaTable` 1,024 B (32 x 32 B) @ `0x00DF5200`, `Code_P72` 2,554 B @ `0x00DF5600..0x00DF5FF9` (6 B free; helper shims @ `0x00DF5623/28/2A/2F`).
* **Memory map (Part B — Reactive Area Saturation Dampener):** `Data_P72_Ext` 32 B @ `0x00DF1800`, `Str_P72_Ext` 87 B @ `0x00DF1820`, `AreaSatTable` 512 B (64 x 8 B) @ `0x00DF1900`, `Code_P72_Ext` 1,186 B @ `0x00DF1B00..0x00DF1FA1` (94 B free).
* **7 Hooks:**
  1. `Hook_P72_Loader` @ `0x00DF0DD8` (5 B) — chains from Patch 71 loader tail, loads 11 `[AirAI]` INI keys.
  2. `Hook_P72_SeaBypass` @ `0x00DE06B0` (5 B) — removes the `add[prov] > 0` bypass inside `Cave_P50B`.
  3. `Hook_P72_AirSupApply` @ `0x006A9668` (7 B) — replaces empty sea/river `-1e6f` sentinel with `AirSupEmptySeaPenalty`, scales contested sea `add[prov]` by `AirSupSeaZoneAddScale`, and caps each contested sea sample to `AirSupSeaZoneMaxScore` (preventing transiting bombers over sea from outscoring land strike cover or tripping the `>= 10.0f` 168h lock-in).
  4. `Hook_P72_RebuildTable` @ `0x0066E2EA` (7 B) — populates `StrikeAreaTable` once per `AIR_SUP` scan (two-pass self + allies; counts `OwnFighterWings` and `pending_plan -> active_plan -> live 0x09` cover).
  5. `Hook_P72_PostScore` @ `0x00DE0A09` (5 B) — enforces land-only `AirSupHomeBaseBonus` and applies proactive additive strike-cover bonus with self-excluding per-area cap and home-defense reserve check.
  6. `Hook_P72_Stride` @ `0x00DF07D0` (6 B) — forces `stride = 1` for `AIR_SUP`-only wings when strike areas are active.
  7. `Hook_P72_ScrambleGuard` @ `0x00672579` (6 B) — restricts `0x09 -> 0x16` (`air_scramble`) conversion to friendly/allied land provinces.
* **14 `[AirAI]` INI keys (`db/mod_settings.ini`):** `AirSupEmptySeaPenalty = -2.0`, `AirSupSeaZoneAddScale = 0.0`, `AirSupSeaZoneMaxScore = 2.5`, `AirSupHomeBaseBonusLandOnly = 1`, `AirSupScrambleFriendlyLandOnly = 1`, `AirSupStrikeCoverBonus = 3.5`, `AirSupStrikeCoverAreaMult = 0.9`, `AirSupStrikeCoverMaxWings = 2`, `AirSupStrikeCoverAllies = 1`, `AirSupHomeDefenseReserveRatio = 0.25`, `AirSupStrikeCoverStrideOne = 1`, `AirSupReactiveAreaMinDivs = 8`, `AirSupReactiveAreaThreatRatio = 1.25`, `AirSupReactiveAreaSaturatedCap = 2.0`.

---

## See Also
* [Nuclear Strike AI Architecture & Targeting Engine](nuclear_ai.md)
* [Front AI Architecture & Evaluation Engine](front_ai.md)
* [Patch 50 Plan: Air AI Deadlock, Target Filtering & Intel Sampling Fixes](../plans/implemented/patch50_air_ai_fixes.md)
* [Patch 56: Airbase Evacuation Fixes, Frontline Airbase Avoidance, `@NUKE_*` Priorities & Overrun Air Unit Mode](../plans/implemented/patch56_airbase_evac_nuke_prio_and_overrun_mode.md)
* [Patch 72: Sea-Zone Air Superiority Fix & Proactive Area-Aware Strike Cover](../plans/implemented/patch72_air_detection_and_sea_air_superiority.md)

### Part C Extension (`VA 0x00DE2000..0x00DE3FFF`, FO `0x0049D000..0x0049EFFF`, 8,192 B)
- Fixes the vanilla `FUN_006ac950` save-load poisoning bug (`Hook_P72_PruneWindow @ 0x006AC98D`, `Hook_P72_PruneCheck @ 0x006AC9C8`): configurable `AirIntelDecayHours` (default `96`) and immediate purging of future-dated (`node.date > cur_date`) nodes left behind when loading an earlier save without restarting.
- Replaces the 10-iteration Monte Carlo `FUN_006acce0` + `FUN_004a4c10` loop for `PLAN_AIR_SUPERIORITY` (`0x47`) via `Hook_P72_AirSupEval @ 0x00671FC6` with a single-pass, 4-channel Fog-of-War-gated, chronologically hourly-bucketed observed-flight scorer (`fn_P72_EvalAirSup`), keeping full Patch 50B/72A parity.
- Adds `fn_P72_IsUnitReady` readiness gating on `StrikeAreaTable` (Pass 1 bombers, Pass 2 cover fighters) and `AreaSatTableV2` (`0x00DE2200`, 64 x 16 B with `friendly_air_atk`), and removes enemy `mission.target` peeking from `BuildAreaSatTableV2`.
- Defaults updated: `AirSupStrikeCoverBonus = 6.0`, `AirSupReactiveAreaMinDivs = 4`. New `[AirAI]` keys: `AirIntelDecayHours = 96`, `AirSupUnifiedScorer = 1`, `AirSupFoWEnabled = 1`, `AirSupActivityRefHours = 12.0`, `AirSupBomberWeight = 2.5`, `AirSupFriendlyBomberMult = 1.5`, `AirSupFighterWeight = 1.0`, `AirSupSuicideRatio = 1.5`, `AirSupMaxReactiveScore = 20.0`, `AirSupReadinessFloor = 0.50`.
- Rebase-friction dampener (`V2_JT_REBASE_VA = 0x00DE2628`, `Data_P72_V2 +0x70..+0x7F`, zero new hooks): raised `AirIntelDecayHours = 144`, added `AirSupShortRebaseMult = 0.80`, `AirSupLongRebaseMult = 0.40`, `AirSupLongRebaseKm = 500.0`, `AirSupLowOrgRebaseMult = 0.50` (using `FN_GET_DIST = 0x0044A9C0`; bypassed for unsafe-airbase evacuations and lost home bases).
