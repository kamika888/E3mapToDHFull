# Support Defense Division-Level Overhaul (Patch 46 Extension)

**Status:** Implemented & Verified (Patch 46 extension) in `scw_tuning/scripts/gen_patch46.py`; patches applied and smoke-tested at the main menu.
**Scope:** `CFrontAI::ManageSupportDefense` (Patch 46) in `scw_tuning/scripts/gen_patch46.py`.
**Goal:** Evaluate support defense at division level. Split a division out of a larger corps when needed, then send it.

---

## 1. Why the current code fails

- Current support defense candidates are whole corps (the units in province list `N + 0x1c2`). Each candidate stores the corps pointer `U`.
- The dispatcher only sends a whole corps with `0x0050b600`. It has no split path.
- When a corps has 9 divisions, the threat guard sees all 9 divisions. In province 342, it computed `rem_divs = 10 - 9 = 1`, then rejected the candidate because `9 > 1 * 2.8`.
- The code could not send 2 divisions and keep 7. It rejected the whole 9-division corps.

## 2. Desired behavior

- Evaluate each division on its own. Grouping must not decide eligibility.
- If a division needs to go and its corps has more than 1 division, split that division into a new 1-division army. Then send the new army.
- If the corps has only 1 division, send it directly. No needless split.
- Send divisions one at a time until odds are low enough, or the donor allowance is used up.

## 3. Configuration

Add one key under `[FrontAI]` in `db/mod_settings.ini`:

```ini
SupportDefenseDivisionLevel = 1   ; 1 = new division-level path, 0 = old corps path
```

- Default: `1`.
- Keep all existing Patch 46 keys and behavior:
  - `EnableSupportDefenseFix`
  - `SupportDefenseStopOdds`
  - `SupportDefenseMinDonorDivs`
  - `SupportDefenseMinRearDonorDivs`
  - `SupportDefenseMaxDonorThreatRatio`
  - `SupportDefenseMinOrgRatio`
  - `SupportDefenseAllowCapitalAndForts`
  - `SupportDefenseAllowRearProvinces`
  - `SupportDefenseSortDonors`
  - `SupportDefenseHijackMoving`
  - `SupportDefenseHijackIncoming`
  - `SupportDefenseDebugLog`
- When `SupportDefenseDebugLog = 1`, write donor math and split events to `sd_debug.log`.

## 4. Candidate record

Use one 16-byte compact record per candidate (4 DWORDs):

| Offset | Field | Meaning |
|---|---|---|
| `+0x00` | `ptr` | Division pointer (division mode) or unit pointer (legacy mode) |
| `+0x04` | `donor_prov_id` | Donor province id `N` |
| `+0x08` | `score` | Sort score |
| `+0x0c` | `adj_enemy_divs` (uint16) | Enemy divisions around `N` (saturate at 65535) |
| `+0x0e` | `is_rear` (uint8) | 1 if `N` has no adjacent enemy province |
| `+0x0f` | flags (uint8) | Reserved / debug flags |

- Division mode stores `div_ptr`; the parent unit is read live from `[div + 0x6c]`, and division counts are read live at dispatch.
- Legacy mode stores `U`; division counts are read live at dispatch.
- Keep the candidate array in the existing 4 KB area `0xDDB400..0xDDC3FF`:
  256 entries × 16 bytes = 4 KB. Do **not** move it to `0xDE1000..`.
- If the array is full (256 entries), stop adding candidates. Keep the current safety behavior.

### Memory map finding (critical)

`0xDE1000..0xDE2FFF` is **not free** in the current patched game:

- Patch 50 uses `.mod` `0xDE0000..0xDE8B70`:
  - `Data_P50` at `0xDE0000`
  - config strings/loader/caves at `0xDE0080..0xDE0C74`
  - `Data_P50_AirPrioCount` at `0xDE0E00..0xDE0F80`
  - `State3GraceTable` at `0xDE0F80..0xDE1080`
  - `Data_P50_AirPrioCache` at `0xDE1100..0xDE8900` (384 tags × 10 rules × 8 bytes)
  - Patch 11 Cave V at `0xDE8A00..0xDE8B70`
- Patch 49 scratch at `0xDE4000` already overlaps `Data_P50_AirPrioCache` (tags above ~150). Current `ai/` files contain no `@AIR_*` rules, so the cache may stay mostly zero now, but this is a latent existing conflict and must not be made worse.
- `.mod` ends at `0xDE9000`. Real free tail is only `0xDE8B70..0xDE9000` (~1.1 KB), plus a tiny gap before `0xDE0000`.
- Therefore Patch 46 must reuse its existing space:
  - Candidate array: `0xDDB400..0xDDC3FF` (compact 16-byte records).
  - Existing code: `0xDDC400..0xDDE000`; pre-change code ended at `0xDDD3BC`; implemented code now ends at `0xDDD6AF`, leaving `0x951` bytes.
  - If the new code overflows `0xDDE000`, place only a small helper in `.mod` tail `0xDE8C00..0xDE8FFF` (or optimize the new code). Do not use `0xDE1000..` or `0xDE4000`.
- The Patch 49/Patch 50 overlap is a separate pre-existing issue. Fix it separately (for example, move Patch 49 scratch to stack/local storage). Do not add new uses of `0xDE4000`.

### Config header layout finding

- `Data_P46` config header is full: 24 DWORDs from `0xDDA140` to `0xDDA19F` (96 bytes); `STR_VA` is `0xDDA1A0`.
- Current strings use 521 bytes and end at `0xDDA3A9`; `PAL_DARK_VA` is `0xDDA400`, giving 87 bytes of slack.
- To add `SupportDefenseDivisionLevel`, shift `STR_VA` forward by 4 bytes (for example to `0xDDA1A4`, or `0xDDA1B0` for alignment). The new key string still fits in the remaining slack.
- Update `gen_patch46.py` symbol generation and the INI appender in `tools/patch_darkest_hour.bat`. No external chunk references the fixed string address.

## 5. Division-level donor accounting

For each donor province `N`, scan every friendly land unit and every division in its division list (`U + 0x26`):

- `total` = all friendly, non-retreating land divisions in `N`, including mission-5 divisions. Count by division, not by corps.
- `quota`:
  - Front donor: `round(total * support_defense_prop)` using the existing `+0.5` then `__ftol` path.
  - Rear donor: `max(0, total - MinRearDonorDivs)` (keep the existing cap, do not apply the prop).
- `sent_now` = live mission-5 divisions in `N` from units **not** in `g_DispUnits`, plus `g_ProvDisp(N)`.
- `stay_now` = friendly, non-retreating land divisions in stationary units in `N`, not mission 5, not in `g_DispUnits` (mirror the existing live `idle_divs_now`: no movement path, `attack_delay == 0`).
  - Moving units are already leaving `N` and are not counted as stayers.
  - Stationary low-ORG, locked, anti-partisan, mission-6, and similar ineligible divisions still count as stayers.
  - In-combat units count only when they meet the existing live idle test (no path and `attack_delay == 0`), as the current code does.
- `required_stay`:
  - Front donor: `max(MinDonorDivs, ceil(adj_enemy_divs / MaxDonorThreatRatio))` when `MaxDonorThreatRatio > 0` and `adj_enemy_divs > 0`; otherwise `MinDonorDivs`.
  - Rear donor: `MinRearDonorDivs`.

Before sending one more division from `N`:

1. `sent_now + 1 <= quota`.
2. If the source unit `U` is stationary (so removing the division reduces `stay_now`), require `stay_now - 1 >= required_stay`. If `U` is moving (already leaving), require `stay_now >= required_stay`.
3. `g_DispUnits` and `g_ProvDisp` have room for the new record.
4. The division is still in an eligible unit in `N`.

Example for province 342:

- `total = 12`
- `sent_now = 2` (mission 5)
- `stay_now = 10` (9 idle + 1 anti-partisan, both stationary)
- `quota = 11`
- `required_stay = max(1, ceil(9 / 2.8)) = 4`

The 9-division idle corps now gives up to 6 divisions. Sending 2 leaves 4 stationary divisions in 342. The threat is `9 / 4 = 2.25 <= 2.8`. The old code rejected the whole corps.

## 6. Candidate scan

Keep the existing donor province checks: adjacent, passable, friendly controller or ally, and rear-province toggle.

For each donor `N`:

1. Scan friendly land units in `N + 0x1c2`.
2. Keep these unit-level filters:
   - not retreating (`+0x17b == 0`)
   - is land
   - owned by this country
   - not in combat (`+0x11c`)
   - `attack_delay == 0` (`+0x176`)
   - mission is not 5 or 6 (`+0x264`)
   - speed `> 0.1` (`0x0051a2f0`)
   - not dispatched this pass (`g_DispUnits`)
   - idle, or allowed by the existing hijack rules for moving and incoming units
3. In division mode, for each division in the unit's division list:
   - Skip locked divisions: `byte [div + 0x157] != 0`.
   - Skip only this division if `cur_org / max_org < SupportDefenseMinOrgRatio`.
     Use `+0xf4` for current ORG and `0x004fd510` with `ECX = div` for max ORG; guard `max_org == 0`.
   - Add one candidate record with `div_ptr`.
   - Do not use the old average-corps ORG check in division mode.
4. In legacy mode (`SupportDefenseDivisionLevel = 0`):
   - Keep the old average-corps ORG check and create one candidate record with the unit pointer.
5. Score: keep the existing donor score (rear > quiet front > moving; prefer donor surplus).
   Add tie-breaks:
   - Division mode: prefer a 1-division parent unit. This avoids a split.
   - Prefer higher ORG ratio.
6. Sort candidates by `score` descending, using the existing insertion sort (now swapping 4 DWORDs).

Additional unit filters for splitting (handled at dispatch, before creating a new unit):

- Source unit must belong to this front AI: `[U + 0x1f4] == this + 0x12`.
  - `0x00689890` registers the new army with this `CFrontAI` and stamps no divisions at that moment (the new army is empty). If a division is split from another AI's unit, its persisted `CDivision + 0x231` tag stays stale. Restrict splits to this front's units.
- Expeditionary forces must not be split: `0x00522770(U)` must equal `[this + 0x1c]`. Otherwise skip the split. Whole-unit dispatch keeps existing behavior.
- Check `word [U + 0x0c] == N->prov_id` before creating `new_u`. The transfer helper compares the full DWORD at `+0x0c` of the old and new units; if they differ, it logs "Unable to transfer division..." and does nothing.

Moving multi-division units:

- Do **not** call `StopMovement(U)` before a split. That would stop the remaining divisions in `U`.
- Default: allow splitting a moving unit only after manual verification that the engine accepts a moving source unit; otherwise skip splitting moving multi-division units (keep existing 1-division hijack behavior, and keep whole-unit hijack only where already supported).
- If splitting a moving unit is enabled, call `StopMovement(U)` only when sending the whole unit `U`, never when splitting.

## 7. Dispatch loop

For each sorted candidate:

1. Re-check `cur_odds > SupportDefenseStopOdds`. Stop if false.
2. Skip if the candidate unit/division was already handled this pass.
3. Re-scan `N` for live donor numbers (Section 5). Check `quota`, `required_stay`, and tracking capacity.
4. Confirm the candidate is still valid:
   - Division mode: read `U = [div + 0x6c]`; verify `U` is the live unit for `N`, `div` is still in `U + 0x22`, and `U` is still eligible in `N`.
   - Legacy mode: `U` is the candidate unit pointer; verify it is still in `N` and eligible.
5. If `U` has 1 division:
   - `send_u = U`.
   - If `U` is moving, call `StopMovement` (`[U] + 0x74`) first.
6. If `U` has more than 1 division (division mode):
   - Run the split prechecks from Section 6.
   - Prepare a local 8-byte `out_typeid` buffer (zeroed; keep it on the stack or in a dedicated local slot, never in `0xDE1000..` or `0xDE4000`).
   - Call `0x00522770` with `ECX = U` to get origin country.
   - Call `0x00689890` with `ECX = CFrontAI*` (`this`), `a2 = &out_typeid`, `a3 = N->prov_id`, `a4 = origin`.
     - Callee cleans 3 args (`ret 0xc`).
     - This function creates a new empty `CLandArmy`, registers it with this `CFrontAI` (`this + 0x12` vtable `+0x1a8`), and appends it to donor `N`'s `CFrontProv + 0x48` list if `N` is in this front's province list. Do not add `new_u` to donor `N` a second time.
     - If `a4 != [this + 0x1c]`, it queues a command to the origin country; the origin check above avoids that path.
   - Call `0x00428ee0(&out_typeid)`; caller cleans 1 arg. If it returns 0, skip this candidate. `new_u = eax - 0x14`.
   - Call `0x0045e6c0` with `ECX = CCountry*` (`[this + 0x1c]`), `a2 = new_u`, `a3 = div_ptr`.
     - Callee cleans 2 args (`ret 8`).
     - The underlying transfer routine `FUN_0047A2F0` returns 3 on success and 0 on failure; it only moves the division when old and new unit province DWORDs at `+0x0c` are equal.
     - Side effects of the transfer: removes the division from old `U`, appends it to `new_u`, sets `div + 0x5c` to the country, sets `div + 0x6c` to `new_u`, clears `div + 0x148`/`+0x14c`, clears dword `+0x60` and word `+0x64`, refreshes old/new unit stats, and can halve ORG only if the division was in the country's strategic-redeployment list (normal province units are not).
   - Verify the split:
     - `new_u` division count == 1.
     - `U` division count == old count - 1.
     - `[div + 0x6c] == new_u`.
     - If any check fails, log and skip dispatch. Do not send empty `new_u`.
   - `send_u = new_u`.
   - Do not call `StopMovement(U)` here.
   - Old `U` stays in `N` with its remaining divisions.
7. Add `send_u` to target `P`'s list with `fn_P46_AddDefenderToFP(fp, send_u)`. Do not add old `U` when a split was used.
8. Record the dispatch:
   - Mark `send_u` in `g_DispUnits` (for a split, this is `new_u`, not old `U`).
   - Add 1 division to `g_ProvDisp(N)` in division mode; in legacy mode add the sent unit's division count.
   - Do not mark old `U` as dispatched after a split, so its remaining divisions can still be candidates.
   - No separate division-dispatch array is required: the moved division leaves `U`, `new_u` is marked as a dispatched unit, and `g_ProvDisp` counts it once.
9. Issue the mission 5 order for `send_u` to `P->prov_id`.
   Use the existing exact `0x0050b600` stack sequence with `ECX = send_u + 0x260`.
10. Recompute odds with `0x006afaf0`, `0x006afdb0`, and `0x00689210`. Continue with the next candidate.

### Edge cases and side effects

- If split creation fails (`0x00689890`/`0x00428ee0` returns 0 or no unit), skip the candidate. Do not send the whole unit.
- If transfer verification fails after `0x00689890` created `new_u`, do not send `new_u`; log the failure. An empty `new_u` may remain in the game. Prechecking the province match and origin/front ownership minimizes this risk.
- For another candidate from the same original `U`, read the live parent `[div + 0x6c]` and split again if `U` still has more than 1 division.
- When all eligible divisions leave `U`, `U` stays in `N` with its ineligible divisions (low ORG, locked, wrong mission, and so on).
- Stop the loop when candidates end, odds are at or below `SupportDefenseStopOdds`, or the donor allowance is used up.
- `0x00689890` auto-adds `new_u` to donor `N`'s `CFrontProv + 0x48` list when `N` is a front province of this front. Later `fn_P46_AddDefenderToFP` adds the same unit to target `P`'s list. Dual membership is also how existing whole-unit dispatch works.
- New `send_u` gets mission 5 before the next tick; existing Patch 46 hooks skip mission-5 units in front movement. Verify manually that the new unit is treated correctly on the next tick.

## 8. Implementation steps

1. Edit `scw_tuning/scripts/gen_patch46.py`:
   - Add `SupportDefenseDivisionLevel` config DWORD; shift `STR_VA` by 4–16 bytes so the new INI key fits before `PAL_DARK_VA`.
   - Compact candidate records to 16 bytes × 256 in the existing `CANDS_VA = 0xDDB400` area.
   - Replace the candidate scan, per-division ORG/locked filters, dispatch loop, and debug rows.
   - Add one split helper (`fn_P46_SplitOneDiv`) using the sequence above.
   - Keep all existing hooks, arrows, Patch 49 interaction, and INI loader chain unchanged.
   - Record only `send_u` in `g_DispUnits`; add capacity guards before creating a split unit.
   - Keep the old corps path when `SupportDefenseDivisionLevel = 0`. Share the compact record and branch at scan/dispatch where possible.
   - Add split failure/success fields to `sd_debug.log`; update the header format if columns are added.
   - Check `gen_patch46.py --check` code end stays `<= 0xDDE000`. If over budget, place the small split helper in `.mod` tail `0xDE8C00..0xDE8FFF` as a separate chunk (Patch 11 Cave V ends at `0xDE8B70`) or compact the code. Do not touch `0xDE1000..` or `0xDE4000`.
2. Add `SupportDefenseDivisionLevel = 1` under `[FrontAI]` in `db/mod_settings.ini` and in the `tools/patch_darkest_hour.bat` INI appender.
3. Delete `.tmp_inject_unitdbg.py`.
   The current live hook at `0x00DDCCEE` is memory-only. It goes away when the game restarts. Do not persist it.
4. Run `scw_tuning/scripts/sync_and_apply_patches.py`.
   It regenerates Patch 46 and Patch 49, stops the game, applies the patches, and byte-verifies the result.

### Separate pre-existing issue to report

- Patch 49 scratch at `0xDE4000` overlaps Patch 50 `Data_P50_AirPrioCache` (`0xDE1100..0xDE8900`). Fix separately before relying on Patch 49 chain-shift with `@AIR_*` rules. Do not expand the overlap for Patch 46.

## 9. Smoke test (only verification step)

After the sync script finishes:

1. Launch the patched `Darkest Hour.exe` from the game root.
2. Wait about 10 seconds for the main menu.
3. Confirm:
   - the game window is open,
   - the main menu is visible,
   - there is no crash and no error dialog,
   - the process is still running.
4. Close the game.

Do not run the SD mini-test saves, the SCW benchmark, or a WW2 soak test.
The user verifies the new behavior manually.
