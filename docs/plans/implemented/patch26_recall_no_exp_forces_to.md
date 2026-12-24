# Patch 26: Immediate Recall of Expeditionary Forces to `no_exp_forces_to` Countries

**Status:** Implemented (Patch 26).

## Executive Summary

**Patch 26** makes `CMilitaryAI::RecallExpeditionaryForces` (`0x00691E70`) check `CAI::m_NoExpForcesTo` (`[pOwner->m_pAI + 0xB8]`) on every AI tick. Previously, adding an ally (such as `NOR`) to `no_exp_forces_to` only blocked *future* grants in `ManageExpeditionaryForces` (`0x00693C05`), while forces *already* lent remained under foreign control until the war ended, the front controller changed, or `exp_force_ratios` was slashed globally.

With Patch 26 enabled (`[AI] RecallNoExpForcesTo = 1` in `db\mod_settings.ini`), any non-fighting, non-retreating, unembarked expeditionary army lent to a tag listed in `no_exp_forces_to` is immediately taken back at the start of the AI tick (`0x0069161D`), allowing it to return directly to `CGarrisonAI` or Patch 21 theater evacuation on that same tick.

---

## Root Cause Analysis

At the start of each AI update (`CMilitaryAI::Update`, `0x0069161D` -> `0x00691E70`), the engine iterates `pOwner->m_listExpForcesSent` (`[pCountry + 0x4508]`):

1. **Safety Filters (`0x00691F67`-`0x00691FBD`)**: Skips armies that are in strategic redeployment/transit (`[+0xC] == 0`), loaded on ships (`[+0x11C] != 0`), in combat (`[+0x176] != 0`), or retreating (`[+0x17B] != 0`).
2. **Recall Triggers (`0x00691FC3`-`0x0069205A`)**: Calls the take-back handler at `0x00692060` (*"`%s takes back '%s' from %s`"*) only if war/alliance/puppet status ended, total lent divisions exceed `exp_force_ratios`, or the front leader in the unit's area changed.
3. **Missing Check**: Unlike `ManageExpeditionaryForces` (`0x00693C05`-`0x00693C20`), the recall loop never checked `CAI::m_NoExpForcesTo.Contains(recipient_id)`.

---

## Architecture & Implementation (Patch 26)

Placed in `.mod` section after Patch 25 (`0x00DD6B76`) starting at **`0x00DD6C00`** (file offset **`0x00491C00`**).

### Data Block (`0x00DD6C00`-`0x00DD6C3F`, 64 bytes, File Offset `0x00491C00`)

| VA | Type | Default | Purpose / INI Key |
|---|---|---|---|
| `0x00DD6C00` | `u32` | `1` | `[AI] RecallNoExpForcesTo` (`1` = enabled, `0` = vanilla) |
| `0x00DD6C10` | `ascii` | `"RecallNoExpForcesTo"` | INI key string under `[AI]` |

### Code Block (`0x00DD6C40`-`0x00DD6C9B`, 91 bytes, File Offset `0x00491C40`)

- **`0x00DD6C40` (`Cave_P26_Init`)**: Reads `[AI] RecallNoExpForcesTo` via `0x00DD63BB` (`fn_P24_ReadIntINI`) and chains to `0x00DCB0C0`.
- **`0x00DD6C5C` (`Cave_P26_RecallNoExp`)**: Hooked at `0x00691FC3`. When enabled (`[0x00DD6C00] != 0`) and `pOwner->m_pAI != NULL`, queries `m_NoExpForcesTo.Contains(recipient_id)` (`[pAI + 0xB8]`, vtable `+0x24`). If present, jumps straight to `0x00692060` (standard take-back routine: stops movement, returns operational control via `0x0045C780`, decrements sent count); otherwise restores `eax = [ebx + 0x0A]`, executes overwritten `mov ecx, [edi + 0x12DA]`, and resumes at `0x00691FC9`.

### Hook Sites

| Hook | Address (VA / File Offset) | Size | Description |
|---|---|---|---|
| **INI Chain Hook** | `0x00DD6817` / `0x00491817` | 5B | `jmp Cave_P26_Init` (chains to `0x00DCB0C0`) |
| **Recall Hook** | `0x00691FC3` / `0x00291FC3` | 6B | `jmp Cave_P26_RecallNoExp; nop` |

---

## Configuration (`db\mod_settings.ini`)

```ini
[AI]
; Immediate Recall of Expeditionary Forces to Blacklisted Recipients (Patch 26):
; Automatically recalls already-lent expeditionary armies when the recipient tag is added
; to no_exp_forces_to, rather than waiting for ratio drops, front controller changes, or peace.
; 0 = Vanilla behavior (only checks no_exp_forces_to when giving new forces)
; 1 = Enabled (immediately take back non-fighting/non-retreating lent armies, default)
RecallNoExpForcesTo = 1
```
