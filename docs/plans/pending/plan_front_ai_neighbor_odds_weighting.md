# Plan: Patch 51 - Neighbor-Province Defense Contribution to FrontAI Odds

**Status:** Proposed. No code, binary, save, or running game state was changed.
This document is the only file created by this task.

## 1. Goal

Make Darkest Hour FrontAI odds calculations see eligible stationary defenders
in neighboring provinces. The estimate must include:

1. Neighbor units that are already committed to the target battle
   (`CCombat` defender side) at full (or separately configured) weight.
2. Neighbor units that can still instant-join under Patch 49 at a separate,
   configurable weight for each odds calculation.

The change must be gated by `SupportDefenseInstantJoin` or
`ReservesInstantJoin`. `enemy_reinf_days` stays unchanged, but the helper must
dedupe against `CFrontProv + 0x48` because attack planning adds moving enemy
units to that list (Section 3.3). `reinforce_odds` stays unchanged because no
odds code reads it (Section 3.3).

## 2. Root Cause and Live 3187 Evidence

Patch 49 adds off-province stationary mission 5 (`support_defense`) and
mission 6 (`reserves`) units to `CCombat + 0x84` (defender side). It does not
add them to `CFrontProv + 0x48`.

`FUN_006afaf0` (DefStr) reads only `CFrontProv + 0x48`. All FrontAI odds
checks call `FUN_006afaf0` for the defender strength and `FUN_006afdb0` for
the attacker strength, then pass both to `FUN_00689210`.

Live evidence (PID 24560, 1938-10-16 11:00):

- `CFrontProv 3187` (`0x39074670`) has `+0x48` count = 1 (one local SPA
  unit, XL Cuerpo, 1 division).
- The `CCombat` defender side (`0x31affc40`) has 6 SPA units, 19 divisions.
- Five off-province units (18 divisions) are already fighting in 3187:
  - `0x3e2c9310`: province 330, mission 5, target 3187, 3 divisions.
  - `0x4297c748`: province 7114, mission 5, target 3187, 2 divisions.
  - `0x4297c1b8`: province 330, mission 5, target 3187, 4 divisions.
  - `0x4297bef0`: province 330, mission 5, target 3187, 3 divisions.
  - `0x4297a8b0`: province 7114, mission 6, target 7114, 6 divisions.
- SPR sees only the local 1-division defender. Its `withdraw_odds = 1.1`
  test fails to see the 18 neighbor divisions that actually joined.

The committed-only contribution would already fix the 3187 case. Potential
neighbor weighting is needed to prevent the same surprise before combat starts,
especially in attack planning and support-defense dispatch.

## 3. Verified Engine Facts and Odds Call Sites

### 3.1 Strength and odds functions

- `FUN_006afaf0` (DefStr): reads `CFrontProv + 0x48`, sums per-unit strength
  through `0x51c3a0`, skips retreating units (`+0x17b`), and applies its
  existing stacking/attacker-list modifiers.
- `FUN_006afdb0` (AttStr): reads `CFrontProv + 0x72`.
- `FUN_00689210`: returns attacker/defender ratio. Returns 0 if AttStr is 0
  and `1e6` if DefStr is 0. Applies terrain and ownership modifiers after the
  ratio.
- `CFrontProv` is allocated as `0x8E` bytes. There is no spare field for a
  neighbor cache or extra value. Do not expand or modify `+0x48`; other logic
  iterates it, and each calculation needs a different weight.
- `CProvince + 0x290` = neighbor count; `+0x298` = 12-byte records:
  `+0` = province ID, `+4` = border type (`4` = impassable), `+8` = flags.
  `CProvince + 0x254` = terrain (`>= 8` = sea).
- `CProvince + 0x1c2` is a province's unit list. Scan neighbor province unit
  lists directly; do not scan the whole country army list.
- `CCombat + 0x74` = combat type (`1` = land); `+0x78` = battle province
  pointer (`[[+0x78] + 0x12]` = province ID); `+0x84` = defender side.
- Defender side (`CLandCombatSide`) has an embedded army list at `+0x50`, with
  head at `[side + 0x54]`; vtable slot `+0x0C` also returns the unit list.
- `CLandArmy`: `+0x0c` current province, `+0x11c`/`+0x120`/`+0x128` combat
  list/count, `+0x17b` retreating, `+0x248` owner country, `+0x264` mission,
  `+0x1f4` AI controller.
- `CDivision + 0x134` = division sub-type ID. `9` = Garrison, `10` = HQ,
  `11` = Militia. This matches the `#ID` values in
  `db/units/division_types.txt` (`# MODEL_9_` in `garrison.txt`,
  `# MODEL_11_` in `militia.txt`) and `CArmy::GetCompositionType`
  (`0x508c60`), and the existing Patch 14 cave checks `9` and `0xb`.
  Older docs that say Garrison = `10` are stale; `10` is HQ and is omitted
  by `GetCompositionType`. Use value `9` for the actual Garrison type.
  Militia (`11`) is not Garrison and stays eligible.
- `CDivision + 0x157` = division lock flag. `CArmy::CanMove` (`0x51a4c0`)
  rejects the whole army if any division is locked. This runtime field is not
  the same as the save `flag` AI membership bits.
- Patch 45 save flag bits 16..18: `1 = GARRISON`, `2 = FRONT`,
  `3 = INVASION` (`CBaseDivision + 0x231`).

### 3.2 All DefStr call sites

There are 13 direct `call 0x6afaf0` sites in the patched executable:

**Eight ratio calculations (each also calls AttStr and `0x689210`):**

| # | Purpose | DefStr | AttStr | Odds | Threshold |
|---|---------|--------|--------|------|-----------|
| 1 | Loop 1 withdraw check (`0x6853c0`) | `0x685697` | `0x6856bb` | `0x6856c8` | `withdraw_odds` (`CFrontAIPrefs + 0x80` = CAI `+0x97c`) |
| 2 | Loop 2 support-defense initial (`0x6853c0`) | `0x685ac4` | `0x685ad0` | `0x685add` | `base_attack_odds` (`prefs + 0x70` = CAI `+0x96c`) |
| 3 | Loop 2 support-defense recheck (`0x6853c0`) | `0x685be4` | `0x685bf1` | `0x685bfe` | `base_attack_odds` |
| 4 | Combat auto-retreat (inlined ManageCombat) | `0x685ef0` | `0x685efd` | `0x685f0a` | constant `1.5` (`0x7e8420`) |
| 5 | Attack planner force sizing (`0x6860f0`) | `0x686f64` | `0x686f93` | `0x686f9f` | `max_attack_odds` (`prefs + 0x78` = CAI `+0x974`) |
| 6 | Attack planner target check (`0x6860f0`) | `0x68790f` | `0x68793c` | `0x68794a` | `max_attack_odds` |
| 7 | Attack planner target flag (`0x6860f0`) | `0x687ed1` | `0x687efe` | `0x687f0a` | constant `3.0` (`0x7e384c`); sets `CFrontProv + 0x82` byte, tested at `0x687fa4` |
| 8 | Attack planner go/no-go (`0x6860f0`) | `0x687fc3` | `0x687ff0` | `0x687ffc` | dynamic `[ebp-0x64]`; starts at `base_attack_odds`, subtracts decay, clamps with `min_attack_odds`, then applies conditional multipliers |

**Patch 46 cave Loop 2 calls:**

- `0x00DDCB3F` / `0x00DDCB50` / `0x00DDCB5F`
- `0x00DDD5D2` / `0x00DDD5E0` / `0x00DDD5EC`

These use Patch 46's `SupportDefenseStopOdds` (current default `0.50`) instead
of `base_attack_odds`. Both must be covered because the Patch 46 fix path
bypasses the vanilla Loop 2 odds sites.

**Three DefStr-only presence/zero checks:**

- `0x6874c9`
- `0x6886ea`
- `0x688f20` (selects org threshold `0.66` at `0x3f28f5c3` versus `0.2` at
  `0x3e4ccccd`)

`CFrontAIPrefs` base is `[CCountry + 0x120] + 0x8FC`. Offsets:
`base_attack_odds +0x70` (CAI `+0x96c`), `min_attack_odds +0x74`
(CAI `+0x970`), `max_attack_odds +0x78` (CAI `+0x974`), `reinforce_odds
+0x7c` (CAI `+0x978`), `withdraw_odds +0x80` (CAI `+0x97c`).

### 3.3 `reinforce_odds`, `enemy_reinf_days`, and double-count control

**`reinforce_odds` is parsed but dead.**

- Stored at `CFrontAIPrefs + 0x7c` (`CAI + 0x978`).
- Parser token `0x44b` is registered at `0x530eb5`.
- Default `1.0` is set in the constructor at `0x6bdc9f`.
- A full scan of `.text` and `.mod` found no instruction that references
  `CAI + 0x978` or reads `prefs + 0x7c`.
- Audited FrontAI functions (`ManageSupportDefense`, `Odds`,
  `MoveUnitsToFront`, attack planner) read other `CFrontAIPrefs` fields, but
  none read `reinforce_odds`.
- It is not applied to `FrStr` or `EnStr` anywhere.

Leave `reinforce_odds` untouched. The attacker-side odds (`AttStr`) are also
unaffected by this patch: Patch 49 instant join is defensive only (mission 5/6
defenders), so only `DefStr` gets neighbor contributions.

**`enemy_reinf_days` is live and modifies `+0x48`.**

- Stored at `CFrontAIPrefs + 0x04` (`CAI + 0x900`), default `6` in the
  constructor at `0x6bdc6f`.
- Read in the attack planner `0x6860f0`: at `0x68677c..0x68678a`, it reads
  `prefs + 0x04`, multiplies by `24` to get hours, and compares that value
  against the travel time from `0x5bc744` for enemy country units whose
  movement queue includes the target province (`[ebx + 4]`).
- Qualifying enemy units that can reach the target within `enemy_reinf_days *
  24` hours are appended to the target `CFrontProv + 0x48` list. Native
  `DefStr` then counts them at full base strength. `enemy_reinf_days` is not a
  separate odds multiplier and is not read by `DefStr` directly.

**Double-count control:** a moving enemy unit can be both appended to `+0x48`
by `enemy_reinf_days` and physically located in a neighbor province. Patch 46
can also append a neighbor unit to `+0x48` after dispatch. The neighbor helper
must skip any `CLandArmy*` already in `+0x48` (and already counted as
committed). The cache key includes `+0x50` list count, so these insertions
invalidate the cache. This dedupe is required and is covered in Sections 4.1,
4.4, and 4.7.

**Decision for `enemy_reinf_days`:** keep it unchanged. Do not disable it when
`SupportDefenseInstantJoin` or `ReservesInstantJoin` is on, and do not
repurpose it as a neighbor-weight multiplier.

- It is only partly redundant. Neighbor weighting covers stationary mission 5/6
  units in adjacent provinces; `enemy_reinf_days` also covers moving enemy
  units from farther away and from other missions.
- Option (a) (ignore it when instant-join is enabled) loses this existing
  mobile-unit awareness during attack planning.
- Option (b) (repurpose as global neighbor-weight modifier) overloads a field
  whose unit is days, changes its documented meaning for existing AI files,
  and removes its travel-time coverage.
- Dedupe against `+0x48` is enough to stop double counting. If per-country
  runtime weight control is wanted later, add a separate token/key instead of
  reusing `enemy_reinf_days` (Section 7, item 6).

## 4. Design

### 4.1 Core formula

At each odds call site, replace the DefStr value with:

```
DefStr_eff = DefStr_base
             + CommittedWeight * committed_raw_strength
             + CalcWeight      * potential_raw_strength
```

- `DefStr_base` is the unchanged return value of `FUN_006afaf0`.
- `committed_raw_strength` is the sum of eligible defender-side units in the
  target province's active land combat that are not already in `+0x48`
  (including units that `enemy_reinf_days` or Patch 46 appended).
- `potential_raw_strength` is the sum of eligible instant-join units in
  passable adjacent land provinces that are not already in `+0x48` (including
  units that `enemy_reinf_days` appended) and not already counted as committed.
- Both sums use the same per-unit strength helper `0x51c3a0` and the same
  per-division iteration as `FUN_006afaf0`, so values are comparable to
  `DefStr_base`.
- Do not add terrain, river, overstack, or multi-combat modifiers in this
  helper. `FUN_00689210` and downstream code keep their native modifiers.
  Downstream multipliers applied after the DefStr call (for example the
  attacker-count scaling in Loop 1) will apply to the combined value.
- Keep `CFrontProv + 0x48` unchanged. All new work is done at each DefStr call
  site, because each site needs its own weight and because `+0x48` is iterated
  by other logic.

### 4.2 Target side and neighbor scope

Determine the target province `P` from `[CFrontProv + 0x04]`.

For each neighbor record of `P`:

- Skip border type `4` (impassable).
- Skip sea/ocean provinces (`terrain >= 8`), unless the target itself is
  handled safely through the existing land-combat checks.
- Determine the defender side from `P`'s controller (`CProvince + 0x3d8`),
  not from the front's own country only. A neighbor province is on the same
  side when its controller is the same country or cooperative with `P`'s
  controller (`0x44a690`). This covers allies and expeditionary forces and
  avoids counting a third-party neutral neighbor.
- For a friendly province, this counts friendly/allied neighbor units. For an
  enemy target in attack planning, this counts enemy/allied defender units in
  neighboring enemy provinces.

### 4.3 Eligibility rules

A unit is eligible only when all of these hold:

1. It is a land army and alive/valid.
2. Global gate passes: `SupportDefenseInstantJoin != 0` or
   `ReservesInstantJoin != 0`. If both are 0, the helper returns 0 and does no
   scan.
3. Mission is 5 or 6, and the matching switch is on:
   - mission 5 requires `SupportDefenseInstantJoin != 0`;
   - mission 6 requires `ReservesInstantJoin != 0`.
4. It is not retreating (`CLandArmy + 0x17b == 0`).
5. It is not locked: no division in the army has `CDivision + 0x157 != 0`.
6. It is not an actual Garrison-type formation: reject the army if any of its
   divisions has `CDivision + 0x134 == 9` (Garrison). Do **not** exclude by
   mission 7/8, static speed, or `CGarrisonAI` tag. Anti-partisan duty
   (mission 7) can be used by regular mobile units, and `CGarrisonAI`-tagged
   units can be mission 5/6 reserves or support-defense units. Mission 7/8
   units are already rejected by the mission 5/6 filter in rule 3. Militia
   (`11`) is not Garrison and stays eligible.
7. Its owner/origin country can cooperate with the target province controller
   (same side check as above).
8. For potential units only: if it is already in another active battle and
   `NeighborOddsIncludeBusy == 0`, exclude it. See Section 4.4.

Do **not** require:

- mission target == `P`: live `0x4297a8b0` has mission 6 target 7114 and still
  joined 3187;
- empty movement queue/path: stationary Patch 49 units can retain a movement
  order such as `movement = { 3187 }` in the save while physically remaining in
  their current province. Use physical province `CLandArmy + 0x0c` and mission
  5/6 instead;
- an active combat in `P` for potential units: attack planning may evaluate an
  enemy province before combat starts. Actual instant-join still requires the
  combat at execution time.

### 4.4 Committed versus potential and busy units

- **Committed:** iterate active land combats in `P` (`CProvince + 0x1aa`
  list, `combat type == 1`, battle province ID == `P`). Read the defender side
  (`CCombat + 0x84`) list. For each defender unit not already present in
  `[CFrontProv + 0x48]` and passing the eligibility gates, add its raw strength
  at `NeighborOddsCommittedWeight` (default `1.0`). Do not apply the busy
  exclusion to a unit in the target battle itself.
- **Potential:** iterate adjacent passable land provinces' unit lists. Skip
  units already in `+0x48` (this includes enemy units that `enemy_reinf_days`
  added and units that Patch 46 dispatched), already counted as committed, or
  already counted from another source. Add eligible units at the calculation's
  weight.
- **Busy definition:** a unit is busy if it has an active combat entry whose
  battle province is not `P`. `NeighborOddsIncludeBusy = 0` (proposed default)
  excludes these units. `NeighborOddsIncludeBusy = 1` includes them in the
  potential sum, still multiplied by the calculation's weight.
- **Deduplication:** dedupe by `CLandArmy*` identity across base `+0x48`,
  committed side, and neighbor scan. Target battle units that are physically
  in a neighbor province (Patch 49 stationary defenders) appear in both the
  combat side and the neighbor list; they must contribute exactly once.
  Patch 46 dispatched units and `enemy_reinf_days` moving enemy units appended
  to `+0x48` must not also contribute as potential neighbors.

### 4.5 Configuration keys and per-calculation weights

Add all new keys under `[FrontAI]` in `db/mod_settings.ini`, near
`SupportDefenseStopOdds`. The existing Patch 49 gate switches stay in
`[Engine]`.

| Key | Type | Proposed default | Used by |
|-----|------|------------------|---------|
| `NeighborOddsWeightWithdraw` | float | `0.50` | #1 Loop 1 withdraw (`withdraw_odds`) |
| `NeighborOddsWeightBaseAttack` | float | `0.50` | #2/#3 Loop 2 (`base_attack_odds`) and Patch 46 cave two Loop 2 calls (`SupportDefenseStopOdds` threshold) |
| `NeighborOddsWeightCombatRetreat` | float | `0.50` | #4 ManageCombat auto-retreat (`1.5`); potential neighbors not yet committed |
| `NeighborOddsWeightMaxAttack` | float | `0.50` | #5/#6 `max_attack_odds` checks |
| `NeighborOddsWeightOverwhelming` | float | `0.50` | #7 hardcoded `3.0` check that sets the `CFrontProv + 0x82` fast-path flag |
| `NeighborOddsWeightAttackThreshold` | float | `0.50` | #8 dynamic attack threshold from `base_attack_odds` / `min_attack_odds` |
| `NeighborOddsPresence` | int `0/1` | `1` | Three DefStr-only zero/presence checks (zero versus non-zero only) |
| `NeighborOddsCommittedWeight` | float | `1.00` | Off-province units already in the target `CCombat` defender side, all calculations |
| `NeighborOddsIncludeBusy` | int `0/1` | `0` | Include neighbor units already fighting in another battle |
| `NeighborOddsDebugLog` | int `0/1` | `0` | Optional per-call debug logging |

**Why these key names?**

- **`NeighborOddsWeightBaseAttack`** replaces the old confusing name
  `NeighborOddsWeightSupportDefense`. It covers Loop 2 (sites #2/#3 and the
  Patch 46 cave calls) because the vanilla threshold is `base_attack_odds`.
  It does not configure support-defense policy or `SupportDefenseStopOdds`;
  those remain separate settings. The Patch 46 cave still uses its own
  `SupportDefenseStopOdds` threshold, but weights neighbor strength in the same
  Loop 2 decision.
- **No `NeighborOddsWeightMinAttack`.** `min_attack_odds` is not a standalone
  comparison threshold. It is only the floor/clamp input inside the dynamic
  attack threshold calculation at site #8. `NeighborOddsWeightAttackThreshold`
  covers that site for both `base_attack_odds` and the `min_attack_odds`
  clamp.
- **No `NeighborOddsWeightReinforce`.** `reinforce_odds` is parsed but never
  read by engine odds code (Section 3.3). Do not add a key for it.
- **`NeighborOddsWeightOverwhelming`** replaces `NeighborOddsWeightAttackFlag`.
  Site #7 compares odds against hardcoded `3.0` and sets the target
  `CFrontProv + 0x82` byte to `1` when odds are at least `3.0`. That byte is a
  fast-path flag: at `0x687fa4`, a value of `1` skips the later dynamic
  threshold check at site #8. The weight applies only to neighbor strength in
  this `3.0` comparison.
- **`NeighborOddsWeightCombatRetreat`:** the combat is already in progress,
  but this site's weight applies to eligible mobile/potential neighbors that
  are not yet committed to that battle. Units already fighting on the target
  `CCombat` defender side use `NeighborOddsCommittedWeight`. Busy units still
  follow `NeighborOddsIncludeBusy`.
- **`NeighborOddsPresence`** replaces `NeighborOddsWeightPresence`. The three
  presence checks only test `DefStr == 0` versus non-zero, so a float weight
  only means enabled/disabled. `1` makes the checks see committed and potential
  neighbor units (so an empty target with neighbor reserves is not treated as
  zero defenders); `0` restores vanilla zero-check behavior. Ratio calculations
  still use their own weights.

Loader rules:

- Parse floats with the same string/float pattern used by Patch 46
  (`GetPrivateProfileStringA` + conversion), not integer INI parsing.
- Missing or invalid value: use the default above.
- Clamp weights to `[0.0, 5.0]`. `0.0` disables neighbor contribution for that
  calculation. Invalid NaN should fall back to default.
- Parse `NeighborOddsIncludeBusy`, `NeighborOddsPresence`, and
  `NeighborOddsDebugLog` as 0/1 (nonzero means on).
- `NeighborOddsDebugLog` emits one line per odds call with target ID,
  calculation ID, base/committed/potential raw strength, weights, presence
  result, and final `DefStr`. Reuse Patch 46 debug conventions if added.
- Do not read or write `enemy_reinf_days` or `reinforce_odds` in this loader.

Rationale for defaults (confirmed for first implementation): committed
defenders are real current combat participants, so weight `1.0`; potential
neighbors may move, die, become locked, or join another battle before the
battle resolves, so `0.50` is a reasonable initial discount. The remaining
settings default to `NeighborOddsIncludeBusy = 0`, `NeighborOddsPresence = 1`,
and `NeighborOddsDebugLog = 0`.

### 4.6 Hook strategy

Do not hook `FUN_006afaf0` entry. Hook each of the 13 `call 0x6afaf0`
instructions with a 5-byte call replacement to a small per-site stub in the
Patch 51 cave:

```
stub(weight_kind):
    pushad / preserve x87 control state as required
    save ecx (CFrontProv*) and the stack argument of FUN_006afaf0
    call P51_GetNeighborContribution(fp, weight_kind, calc_kind)
    save returned float in scratch
    restore ecx and stack argument
    call original FUN_006afaf0   ; returns DefStr_base in ST(0)
    fld scratch_extra
    ; add extra to ST(0)
    return to original caller with the same ret 4 convention
```

Stubs must preserve calling convention and FPU stack balance. The original
`FUN_006afaf0` is `__thiscall` with a stack argument and returns with `ret 4`;
the stub must present the exact same stack shape to callers.

Coverage:

- Vanilla 8 ratio sites and 3 presence sites (11).
- Patch 46 cave 2 DefStr sites (`0x00DDCB3F`, `0x00DDD5D2`). `gen_patch46.py`
  must expose or assert these exact addresses, or Patch 51 must apply fixed
  chunks after Patch 46 with signature verification. Prefer updating/validating
  both generators so a future Patch 46 layout change fails loudly instead of
  patching stale bytes.
- Use boolean `NeighborOddsPresence` for the three presence checks. When `1`,
  the stubs add committed + potential neighbor strength (presence test only;
  weight `1.0` is sufficient because only zero versus non-zero matters). When
  `0`, the stubs pass through vanilla DefStr unchanged. Ratio calculations are
  not affected by this boolean; they use their own weights.

### 4.7 Caching and scratch layout

On-demand scanning of neighbors at every odds call is simple but can be costly
in a large war. Use a small fixed cache in Patch 51 scratch, not per-province
global arrays:

- Current map has 8027 `Province.csv` lines; a full per-province float array
  does not fit in the remaining `.mod` scratch.
- Cache entry key: `(date/hour stamp, CFrontProv* fp, province ID,
  fp+0x50 list count)`.
- Cache value: `committed_raw_strength`, `potential_raw_strength` (raw floats
  before weights).
- 64 entries x 24 bytes = 1536 bytes; recompute on miss or full table.
- `fp+0x50` count changes when Patch 46 appends a dispatched unit or when the
  attack planner appends an `enemy_reinf_days` moving unit to `+0x48`, so the
  cache invalidates automatically after those insertions. Units added by
  `enemy_reinf_days` are thereby skipped by the neighbor scan.
- Hour/date key prevents carrying values across AI ticks. Combat list changes
  within the same hour may leave values stale for up to one tick; acceptable
  for an hourly AI estimate. If needed, include target combat pointer/side
  count in the key.
- Helper must work on transient `CFrontProv` objects created inside the attack
  planner (`0x6860f0`), not only objects reachable from front lists.

Scratch allocation must not overlap Patch 49/50 data/code. Current Patch 50
occupies around `0x00DE0000..0x00DE0F16`; Patch 51 should allocate a new data
block and code block after it, within `MOD_VA_END = 0x00DE9000`, and chain its
loader after the Patch 50 loader tail. Verify exact free ranges in the
generator before writing chunks.

### 4.8 Patch numbering and loader

- Next free patch slot is Patch 51 (Patch 50 is already Air AI).
- Follow `scw_tuning/scripts/gen_patch49.py` / `gen_patch46.py` patterns:
  data/string/code blocks, INI loader, init chain jump, signature checks,
  generator output chunks.
- The loader must read `[FrontAI]` keys and set defaults before any AI tick.
- Do not read or modify `enemy_reinf_days` or `reinforce_odds`.
- Do not modify `db/events/spain.txt` or unrelated uncommitted files.
- Current running game locks `Darkest Hour.exe`; implementation must patch the
  modified copy and update both patcher copies after closing the game, then
  verify SHA256. This plan only describes that future workflow.

## 5. Additional Issues and Factors Found in the Second Pass

1. **`+0x48` must stay untouched.** It is used for retreat/other iteration
   and has one list, while each odds calculation needs its own weight.
   Adding into `+0x48` would also cause double counting with Patch 46 dispatch
   and would leak across calculations.
2. **There are 13 DefStr call sites, not 8.** The Patch 46 cave has its own
   Loop 2 odds calls at `0x00DDCB3F` and `0x00DDD5D2`; vanilla Loop 2 sites
   are bypassed when Patch 46 fix path is active. Missing either path leaves
   the bug active in that configuration.
3. **Committed and potential defenders need different treatment.** The live
   3187 failure is caused by committed units missing from `+0x48`; potential
   neighbors are forecasts. Weighting both with one number either fails to fix
   actual combat or makes pre-combat planning too optimistic. The formula
   keeps them separate.
4. **Dedup is essential.** Patch 49 stationary defenders are both in the
   target combat side and physically in neighbor provinces. Patch 46 dispatch
   appends a neighbor unit to `+0x48` while it remains physically in the
   neighbor. The attack planner also appends moving enemy units to `+0x48`
   through `enemy_reinf_days`. Dedup by unit pointer across base list, combat
   side, and neighbor scan; invalidate cache when `+0x48` count changes.
5. **Mission target and movement queue are unreliable filters.** Live
   `0x4297a8b0` has mission 6 target 7114 and `movement = { 3187 }` while
   stationed in 7114; requiring target == P or an empty move path would miss
   the very units that cause the 3187 case.
6. **Garrison definition is resolved: actual Garrison sub-type only.** Use
   `CDivision + 0x134 == 9` to identify Garrison divisions. Exclude an army if
   any of its divisions is type `9`. Do not exclude by mission 7/8, static
   speed, or `CGarrisonAI` tag. In `autosave3.eug`, 73 of 74 `mission =
   reserves` units are `CGarrisonAI`-tagged, so a tag-based rule would remove
   almost all `ReservesInstantJoin` contributions. Regular mobile units can use
   mission 7 (anti-partisan), and `CGarrisonAI` units can be mission 5/6
   reserves or support-defense units. Mission 7/8 units are already excluded
   by the mission 5/6 gate. Militia (`11`) is not Garrison and remains eligible.
   Locked divisions (`+0x157`) are still excluded.
7. **Locked means runtime `+0x157` on any division.** Use the same test as
   `CArmy::CanMove`; do not confuse it with save flag bits 16..18.
8. **Busy units and multi-combat penalty.** A unit already fighting another
   battle may suffer native multi-combat penalties; the scalar neighbor sum
   does not model that penalty. `NeighborOddsIncludeBusy` defaults to exclusion;
   if enabled, keep the weight discount.
9. **Allies and third-party neighbors.** Use the target province controller
   and `0x44a690` cooperation, not the front's own country only. This counts
   allied neighbors correctly and excludes neutral third parties.
10. **Multiple combats or no active combat.** A province can have more than
    one combat entry; iterate active land combats with battle province == P
    and dedupe units. For an enemy target in attack planning there may be no
    combat at all; committed strength is 0 and only potential neighbors apply.
11. **Loop 2 feedback with Patch 46 dispatch.** Before dispatch, a candidate
    reserve in a neighboring province is counted as potential; after Patch 46
    appends it to `+0x48`, it is counted at full base value and removed from
    potential. This can stop dispatch earlier or make odds step up after a
    dispatch. Test for oscillation and tune `NeighborOddsWeightBaseAttack`;
    cache invalidation on `+0x48` count change is required.
12. **Presence and zero-defense paths.** `FUN_00689210` returns `1e6` when
    DefStr is 0. If a target has no local defender but neighbor reserves exist,
    all three presence checks and all ratio calls must be consistent. The three
    checks are at `0x6874c9`, `0x6886ea`, and `0x688f20`; `0x688f20` also
    changes the org threshold between `0.66` and `0.2`. Use boolean
    `NeighborOddsPresence` (`1` = include neighbor presence, `0` = vanilla
    zero checks) so the behavior is easy to disable without touching ratio
    weights.
13. **Attack planner is skipped when `CFrontAI + 0x11E != 0`.** Live SPR front
    has `+0x11E = 1`, so the 3187 test exercises Loop 1 withdraw but not
    attack planner sites #5-#8. Build a separate test scenario with a front
    where `+0x11E == 0` to cover attack planning.
14. **STEM and Patch 18 interactions.** Preserve Patch 18's `mission == 5`
    auto-retreat guard and STEM evacuation logic; do not count a stalled
    evacuation/reserve unit if it is excluded from front control (`front +
    0xC8`) and not actually instant-join eligible. Check STEM units on mission
    5/6 during testing.
15. **Multi-front double counting.** Two adjacent targets can both count the
    same neighbor reserve unit in their separate estimates. In reality one unit
    may assist multiple battles (with multi-combat penalties), so this is an
    approximation. Weight discount and optional debug logging make it tunable;
    cross-front accounting can be a later enhancement if needed.
16. **Performance and no recursion.** Scanning at every call site in attack
    planner loops can be expensive; use the small cache. Helper must be
    read-only: no movement orders, no mission changes, no `FUN_006afaf0`
    recursion, no heap allocation.
17. **`reinforce_odds` untouched and verified dead.** Parser token `0x44b`
    writes `CFrontAIPrefs + 0x7c` (`CAI + 0x978`), constructor default `1.0` at
    `0x6bdc9f`, but no instruction in `.text` or `.mod` reads that field. No
    audited odds site uses it for `FrStr`/`EnStr`. Leave it unchanged. Attacker
    side is unaffected because instant-join is defensive (mission 5/6) only.
18. **Default weight balance risk.** Counting potential neighbors makes both
    AI sides more cautious when attacking defended provinces. `0.50` is a
    starting value; per-calculation keys allow tuning without further code
    changes. Setting all weights to `0.0` must reproduce current behavior
    exactly except for committed contribution (which also becomes 0 if
    `NeighborOddsCommittedWeight = 0.0`).
19. **`enemy_reinf_days` overlap and attack planner.** `enemy_reinf_days`
    adds moving enemy units to `CFrontProv + 0x48` within `enemy_reinf_days *
    24` hours of the target. This overlaps with neighbor counting only when such
    a unit is also an eligible stationary mission 5/6 neighbor. Keep
    `enemy_reinf_days` unchanged and rely on the `+0x48` dedupe (Section 3.3);
    options (a) ignore when instant-join is on and (b) repurpose as global
    weight modifier are rejected for the reasons in Section 3.3.

## 6. Staged Implementation Plan (Future Work)

### Stage 0 - Confirm remaining runtime details (debugger/read-only)

1. Verify active combat list offset `CProvince + 0x1aa` and side list
   `[side + 0x54]` enumeration on live 3187 combat.
2. Verify `CLandArmy + 0x11c` combat list/count and battle province comparison
   for the busy check, including a unit in multiple combats.
3. Verify `CUnit`/`CLandArmy` division list offset used by `FUN_006afaf0` and
   that the same `0x51c3a0` loop is usable without side effects.
4. Confirm the Garrison sub-type check on live units: `CDivision + 0x134 ==
   9` for Garrison only, `11` for Militia, `10` for HQ. Verify no mission 7/8,
   static-speed, or `CGarrisonAI`-tag filter is applied, and that locked
   divisions (`+0x157`) are excluded.
5. Confirm exact Patch 46 cave call-site addresses and Patch 50 free `.mod`
   range on the current modified executable.
6. Confirm the `enemy_reinf_days` path into `+0x48` and the dedupe on a test
   front where `CFrontAI + 0x11E == 0`: an eligible enemy unit moving to the
   target inside `enemy_reinf_days * 24` hours appears once in `+0x48` and is
   skipped by the neighbor scan.

### Stage 1 - Generator and loader

1. Create `scw_tuning/scripts/gen_patch51.py` (or extend the existing patch
   generator workflow) with `[FrontAI]` float keys, clamps, defaults, and
   `NeighborOddsIncludeBusy`, `NeighborOddsPresence`, `NeighborOddsDebugLog`.
   Do not add or read `reinforce_odds`; leave `enemy_reinf_days` untouched.
2. Add Patch 51 cave code:
   - `P51_GetNeighborContribution(fp, calc_id)`
   - `P51_UnitEligible(unit, target_prov, committed)`
   - `P51_UnitStrength(unit)`
   - `P51_IsBusy(unit, target_prov)`
   - small cache in scratch
   - per-site stubs for all 13 DefStr call sites
3. Ensure Patch 46 cave call sites are hooked/validated and both vanilla and
   Patch 46 paths are covered.
4. Chain Patch 51 loader after Patch 50 loader; verify `.mod` bounds and all
   target bytes with pre-patch signature checks.
5. Apply to the modified copy only after closing the game; verify SHA256 and
   keep existing Patch 49 behavior intact.

### Stage 2 - Functional verification

1. Reproduce SPR 3187 from `autosave3` or an equivalent mini-test:
   - Before Patch 51: local DefStr sees 1 defender; `withdraw_odds` fails.
   - After Patch 51: committed contribution includes the 5 off-province
     defender units (18 divisions) not in `+0x48`; SPR stops/withdraws when
     odds fall below `withdraw_odds = 1.1`.
   - Verify no double count (5 units counted once, base local 1 unit counted
     once).
2. Verify committed contribution alone works even with all potential weights
   `0.0` (isolates the live bug fix).
3. Verify per-calculation weights with synthetic thresholds:
   - withdraw: weight 0 vs 0.5 vs 1.0 changes Loop 1 outcome as expected;
   - combat auto-retreat (1.5): potential mobile neighbor support
     prevents/adjusts retreat; committed units use committed weight;
   - Loop 2 base attack: dispatch decision and recheck change, no oscillation
     or double count after Patch 46 dispatch;
   - `max_attack_odds`, `3.0` overwhelming flag, dynamic attack threshold and
     `min_attack_odds` clamp: test on a front with `+0x11E == 0`; neighbor
     reserves reduce attack commitment or stop attack;
   - presence checks: empty target province with neighbor reserves no longer
     treated as zero defenders; org threshold path checked;
   - `enemy_reinf_days` overlap: with `+0x11E == 0` and
     `enemy_reinf_days > 0`, a moving enemy unit inside the day range that is
     also adjacent/eligible is counted once (base `+0x48`, skipped by helper), a
     stationary mission 5/6 neighbor without movement is counted as potential,
     and a unit outside the day range is not double counted.
4. Switch matrix:
   - both `SupportDefenseInstantJoin=0` and `ReservesInstantJoin=0`:
     contribution exactly 0 for every site;
   - only one on: only matching mission 5 or mission 6 units counted;
   - `NeighborOddsIncludeBusy=0/1`: busy unit excluded/included;
   - locked division in neighbor army excluded;
   - actual Garrison type (`CDivision + 0x134 == 9`) excluded; Militia (`11`),
     regular mobile mission 7 units (already rejected by mission 5/6 gate),
     and `CGarrisonAI`-tagged mission 5/6 units handled by type, not tag;
   - moving/retreating neighbor behavior as defined; no reliance on empty
     movement queue;
   - sea and impassable neighbors ignored; allied neighbor counted; neutral
     neighbor ignored.
5. Robustness:
   - no crash with no combat, multiple combats, null/empty unit lists,
     transient `CFrontProv` in attack planner;
   - verify FPU stack/register preservation around all 13 stubs;
   - verify time performance with a large active front (e.g., Barbarossa or
     China soak), cache hit/miss behavior, and no AI turn slowdown.
6. Regression:
   - normal battles with no neighbor instant-join units keep old odds
     behavior (with default weights only committed/potential 0);
   - `reinforce_odds` behavior is unchanged; `enemy_reinf_days` behavior is
     unchanged except for dedupe against neighbor scanning;
   - existing Patch 46 support-defense dispatch, Patch 48/49 stationary
     behavior, and Patch 18 STEM behavior remain intact;
   - save/reload keeps working; no save format change.

## 7. Decisions and Remaining Confirmations

1. **Garrison definition - resolved:** exclude only actual Garrison-type
   formations (`CDivision + 0x134 == 9`, any such division in the army) and
   locked units (`CDivision + 0x157`). Do not exclude by mission 7/8, static
   speed, or `CGarrisonAI` tag. Mission 7/8 units are already rejected by the
   mission 5/6 gate; `CGarrisonAI`-tagged mission 5/6 units and Militia (`11`)
   stay eligible. The earlier garrison question is closed.
2. **Default weights - resolved:** `0.50` for potential per-calculation
   weights, `1.00` for committed, `NeighborOddsIncludeBusy = 0`. Also add
   `NeighborOddsPresence = 1` and `NeighborOddsDebugLog = 0`.
3. **Presence checks - revised:** replaced float
   `NeighborOddsWeightPresence` with boolean `NeighborOddsPresence` (default
   `1`). Confirm that default; set `0` to keep the three zero checks at vanilla
   behavior while ratio calculations still use neighbor weights.
4. **Committed weight scope - resolved:** one shared
   `NeighborOddsCommittedWeight = 1.0` for all calculations.
5. **Debug logging - resolved:** add `NeighborOddsDebugLog` (default `0`) in
   the first implementation.
6. **`enemy_reinf_days` - keep unchanged plus dedupe (Section 3.3).**
   Alternatives rejected: (a) ignoring it when `SupportDefenseInstantJoin` or
   `ReservesInstantJoin` is on loses existing moving-enemy coverage from any
   distance; (b) repurposing it as a global neighbor-weight modifier changes
   its day-valued meaning and also loses that coverage. Confirm this choice,
   or name (a) or (b) if a different behavior is required.

## 8. Files Expected to Change Later (Not Changed in This Plan)

- `scw_tuning/scripts/gen_patch51.py` (new generator)
- `scw_tuning/scripts/gen_patch46.py` (expose/assert cave odds call sites)
- `tools/patch_darkest_hour.bat` (Patch 51 chunk, updated hashes/comments)
- `db/mod_settings.ini` (`[FrontAI]` neighbor odds keys)
- Possibly `docs/plans/README.md` (catalog entry once implemented)

No source, binary, save, or scenario file was modified now.
