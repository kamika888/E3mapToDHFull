# Patch 28: Stale Sea-Transport Cancellation & Transport-Capacity Queue Cap

**Status:** Implemented (Patch 28).

## Executive Summary

**Patch 28** fixes a retail `CInvasionAI` bug discovered in `scenarios/save games/autosave3.eug` (`1938-02-12 23:00`), where `CHI` amassed **44 divisions** in coastal province `1325` (Qinzhou, Guangdong) instead of defending the Chinese mainland, with nothing logged in `invasions.txt`.

Two interlocking vanilla behaviors caused the pileup:
1. **No cancellation for peaceful sea-transport orders when the target falls to an enemy (`0x0069F7FC`)**: Both `CFrontAI` (`0x00693E8F`) and `CGarrisonAI` (`0x0068DFC3`/`0x0068E18E`) enqueue troops for peaceful sea-transport into cut-off friendly pockets (`bIsAttack = 0` at `[unit + 0x29C]`, `staging_port = 0` at `[unit + 0x294]`). If an enemy captures the target province while units are waiting to embark or mid-voyage, `CInvasionAI` only checks whether the controller is an **ally** whose area has zero need--never cancelling for enemy controllers--and instead keeps them locked forever until a ship embarks each corps one by one and sails into the enemy sea zone to attempt a 1-division suicide landing (`0x0069FB4B`) or abort at sea (`0x0069FE5E`).
2. **Uncapped sea-transport queue (`0x006A0DE0`)**: `CInvasionAI::CanSeaTransport` only checks that a country owns at least 1 transport ship (`[CInvasionAI + 0xC4]` count >= 1) with zero limit on how many land divisions are queued behind it. With only 2 damaged transports (`Di'1 Jiandui`, sailing `Di'5 Jun` at `5889` -> `6498`), `CHI` pulled **42 divisions** into `1325` (Qinzhou) off the mainland and left them digging in (`dig_in = 30`) for months.

Patch 28 fixes both with INI toggles under `[AI]` in `db\mod_settings.ini`:
- **`CancelStaleSeaTransport = 1`**: Cancels peaceful sea-transport orders (`bIsAttack == 0 && staging_port == 0`)--both unembarked AND mid-voyage--when the target province is no longer friendly/accessible, halting transport fleets (unless carrying another real attack invasion or engaged in naval combat) so `CInvasionAI` (`0x006A0B14`) sails them back to the nearest friendly port to unload safely.
- **`SeaTransportQueueCapMultiplier = 2`**: Caps unembarked non-evacuation sea-transport queueing once queued unembarked divisions reach `transport_ships * Multiplier` (`0` = uncapped/vanilla), while always exempting already-embarked units and countries in `evac_mode` (Patch 21/22).

---

## Verified Root Cause Analysis

### 1. Savegame Evidence (`autosave3.eug`, `1938-02-12 23:00`)
- Of `44` `CHI` divisions in `1325` (Qinzhou), `2` were local garrisons (`target = 1325`) and **`42` were queued for sea-transport to enemy-controlled provinces**:
  - `1239` (Ningbo, `U87`): `19` corps in `1325` + `2` marching (`Di'17 Jun` from `1294`, `Di'99 Jun` from `1327`)
  - `1240` (Yongjia, `U87`): `10` corps in `1325`
  - `6498` (Yuyao, `U87`): `7` corps in `1325` + `Di'5 Jun` at sea aboard `Di'1 Jiandui` in `5889`
  - `5640` (Jiaoxian, `JAP`): `3` corps in `1325`
  - `3775` (Rongcheng, `U87`): `2` corps in `1325`
  - `5650` (Wuqiu, `JAP`): `1` corps in `1325`
- Comparing monthly saves (`Nov 1, 1937` through `Feb 12, 1938`) showed **0** units acquired `target = 1239` after `1239` fell to `JAP`/`U87` in December 1937; all 42 corps were queued while the coastal pockets were still friendly and stayed trapped in `1325` after those pockets fell.
- `CInvasionAI` picks the embarkation port closest to each army's starting province (`0x0069FE85`-`0x006A00D4`), routing armies from Western/Central China into `1325` (Qinzhou).

### 2. Binary Paths Audited (`Darkest Hour_original.exe` vs `Darkest Hour_modified.exe`)
- **`0x0069F7FC`-`0x0069F871`**: Vanilla `CInvasionAI::Update` checks `pTargetCtrl->IsAllied(pCountry)` (`0x0044B300`) and jumps directly to `0x0069F871` (keep transporting) whenever `pTargetCtrl` is hostile. (Hook `0x00DCA7E0` from Patch 10/19 only cancels allied targets under `0x0044B300` when an expeditionary/evac check fails.)
- **All 17 `CInvasionAI::RemoveUnit` (`vtable + 0x1AC`) sites audited**: None cancel unembarked `bIsAttack == 0` orders for enemy-held targets. The only enemy-target cancellation is `0x0069FE5E`, which only runs *after* a transport embarks the unit and sails all the way to the enemy's sea zone, and only if combat odds fail (otherwise launching a 1-division suicide assault at `0x0069FB4B`).
- **Mid-voyage Option 2 return-to-port path (`0x0069EC0E` & `0x006A0B14`)**: When an embarked cargo unit is removed via `RemoveUnit` (`vtable + 0x1AC`) -> `CMilitaryAI::AddUnit` (`vtable + 0x1A8`) and `pFleet->StopMovement()` (`vtable + 0x74`) is called, `CInvasionAI`'s fleet cleanup loop (`0x006A0B14`-`0x006A0BC2`) sees the fleet is no longer needed (`0x006A1450`), finds the nearest friendly port (`0x006A1950`), and sails it home to unload safely.

---

## Architecture & Memory Map (Patch 28)

Placed in `.mod` section after Patch 27 (`0x00DD6F2F`; `8,400` bytes free through `0x00DD8FFF`), starting at **`0x00DD7000`** (file offset **`0x00492000`**).

### Data Block (`0x00DD7000`-`0x00DD705F`, 96 bytes, File Offset `0x00492000`)

| VA | Type | Default | Purpose / INI Key |
|---|---|---|---|
| `0x00DD7000` | `u32` | `1` | `[AI] CancelStaleSeaTransport` (`1` = enabled, `0` = vanilla) |
| `0x00DD7004` | `u32` | `2` | `[AI] SeaTransportQueueCapMultiplier` (`N` = max `N * transports`; `0` = uncapped) |
| `0x00DD7010` | `ascii` | `"CancelStaleSeaTransport"` | INI key string under `[AI]` |
| `0x00DD7030` | `ascii` | `"SeaTransportQueueCapMultiplier"` | INI key string under `[AI]` |

### Code Block (`0x00DD7060`-`0x00DD71D4`, 372 bytes, File Offset `0x00492060`)

- **`0x00DD7060` (`Cave_P28_Init`)**:
  - Chained from Patch 27's INI init tail (`0x00DD6D7D`, replacing `jmp 0x00DCB0C0`).
  - Reads `[AI] CancelStaleSeaTransport` into `0x00DD7000` and `[AI] SeaTransportQueueCapMultiplier` into `0x00DD7004` via `fn_P24_ReadIntINI` (`0x00DD63BB`), then chains to `0x00DCB0C0`.
- **`0x00DD708B` (`Cave_P28_CancelHostileSeaTransport`)**:
  - Chained from `0x00DCA813` (which jumps to `0x0069F871` when `pTargetCtrl != NULL && pTargetCtrl != pCountry` is not handled by Patch 10/19's allied cancellation).
  - Context: `ebp = CInvasionAI*`, `ebx = CLandUnit*`, `esi = pTargetProv`, `edi = pCtrl`.
  - Guards:
    1. `[0x00DD7000] != 0`
    2. Peaceful sea-transport only: `byte [ebx + 0x29C] == 0` (`bIsAttack == 0`) AND `dword [ebx + 0x294] == 0` (`staging_port == 0`), preserving real amphibious invasions.
    3. Target is NOT friendly/accessible: `!pCountry->HasFriendlyAccess(pTargetProv, 0)` (`0x004A3020`) AND `pCountry->m_pDiplomacy->m_MasterTag != pCtrl->tag`.
  - If unembarked (`[ebx + 0x2AE] == 0`): calls `CLandUnit::StopMovement()` (`vtable + 0x74`, safe during combat via `0x0051BE90`) and jumps to `0x0069F84A` (`RemoveUnit` -> `CMilitaryAI::AddUnit`).
  - If already embarked (`pFleet = [ebx + 0x2AE] != NULL`):
    - If `pFleet` is currently in naval combat (`[pFleet + 0x11C]` count != 0): keeps until combat finishes (`jmp 0x0069F871`).
    - Otherwise scans `pFleet`'s cargo list (`[pFleet + 0x2AA]`): if NO other embarked land unit has `bIsAttack != 0` or `staging_port != 0`, calls `pFleet->StopMovement()` (`vtable + 0x74`).
    - Jumps to `0x0069F84A` (`RemoveUnit` -> `CMilitaryAI::AddUnit`). Later in the same tick (`0x006A0B14`), `CInvasionAI` sees the transport has no remaining orders (`0x006A1450`), calls `FindNearestFriendlyPort` (`0x006A1950`), and sails home to unload.
- **`0x00DD714E` (`Cave_P28_SeaTransportQueueCap`)**:
  - Hooked at `0x006A0DE6` inside `CInvasionAI::CanSeaTransport` (file offset `0x002A0DE6`, 6 bytes: `jmp 0x00DD714E; nop`, replacing `lea ecx, [ebp + 0xC4]` = `8D 8D C4 00 00 00`).
  - Calls `0x00527FB0` to get `transport_ships`; if `<= 0`, rejects (`jmp 0x006A0FD3`).
  - Exempts (`jmp 0x006A0DF9`):
    - `SeaTransportQueueCapMultiplier <= 0`
    - Already-embarked units (`[pUnit + 0x2AE] != 0 || [pUnit + 0x0C] == 0`)
    - Countries in `evac_mode` (`fn_P21_IsEvacActive` `0x00DD5094` returns `1`)
  - Otherwise sums divisions across all unembarked units currently in `[CInvasionAI + 0xB4]`; if `queued_divs >= transport_ships * Multiplier`, rejects (`jmp 0x006A0FD3`) before `CFrontAI`/`CGarrisonAI` can pull more mainland divisions to ports.

### Hook Sites Summary

| Hook | Address (VA / File Offset) | Size | Description |
|---|---|---|---|
| **INI Chain Hook** | `0x00DD6D7D` / `0x00491D7D` | 5B | `jmp 0x00DD7060` (`Cave_P28_Init`, chains to `0x00DCB0C0`) |
| **Cancel Hook** | `0x00DCA813` / `0x00485813` | 5B | `jmp 0x00DD708B` (`Cave_P28_CancelHostileSeaTransport`) |
| **Queue Cap Hook** | `0x006A0DE6` / `0x002A0DE6` | 6B | `jmp 0x00DD714E; nop` (`Cave_P28_SeaTransportQueueCap`) |

---

## Modified Files & Deployed Binary

1. `db/mod_settings.ini`:
   - Added under `[AI]`:
     ```ini
     CancelStaleSeaTransport = 1
     SeaTransportQueueCapMultiplier = 2
     ```
2. `tools/patch_darkest_hour.bat` (mirrored byte-for-byte to `..\..\patch_darkest_hour.bat`):
   - Added Patch 28 data block (`0x00DD7000`), code block (`0x00DD7060`-`0x00DD71D4`, 372 bytes), 3 hook sites, and `Sig28Patch` verification.
   - Previous SHA256 (`$PREV_V97_SHA256`): `4073DB50449D602BCFB46BD9B7B9FC14283513F21F5C58C051635CF565070377`
   - Deployed SHA256 (`$PATCH_SHA256`): `866D02552557CC1D2D6D3BB3BC72ED04C8D0DA1C7D3107AA2F8075B162E2EF0C`

---

## Verification

### Automated Verification
- Assembled and disassembled all Patch 28 caves via Capstone and verified all 3 hook targets and data fields in `..\..\Darkest Hour_modified.exe` (`SHA256 = 866D02552557CC1D2D6D3BB3BC72ED04C8D0DA1C7D3107AA2F8075B162E2EF0C`).
- `tools\patch_darkest_hour.bat` mirrored 1:1 to `..\..\patch_darkest_hour.bat` (`196,997` bytes), with `Darkest Hour_modified.exe` passing all 28 signatures.
- Note: Active `Darkest Hour.exe` was locked by the running game during deployment; close the game and re-run `patch_darkest_hour.bat` to update the active executable.

### Manual In-Game Verification
1. Load `scenarios/save games/autosave3.eug` (`1938-02-12 23:00`) and run past `CHI`'s next daily AI tick.
2. Confirm all 42 stale sea-transport divisions at `1325` (Qinzhou)--and stragglers like `Di'17 Jun`--have their enemy targets cleared and are reassigned by `CMilitaryAI` back to mainland defense.
3. Confirm `Di'1 Jiandui` at sea in `5889` aborts its voyage toward `6498`, returns `Di'5 Jun` to the nearest Chinese port, and unloads safely without attempting a 1-division suicide assault on Yuyao.
4. Confirm real amphibious invasions (`invasions.txt` entries with `bIsAttack = 1`) and `evac_mode` evacuations remain completely unaffected.
