# Patch 52: Persist AI Unit Missions Across Savegame Reload

> [!NOTE]
> **Status: Implemented & Play-test Verified (Patch 52).**
> Built into `Darkest Hour_modified.exe` (`SHA256: 7FE76199D5228FC03C03F5122DAC944EC2637F0260A3E1158930096F4341850D`),
> registered in [`tools/patch_darkest_hour.bat`](../../../tools/patch_darkest_hour.bat) (`$PATCH52_CHUNKS`),
> mirrored to `..\..\patch_darkest_hour.bat`, and exposed via
> `[AI] PersistAIMissionsOnReload = 1` in [`db/mod_settings.ini`](../../../db/mod_settings.ini).
> Generator script: [`scw_tuning/scripts/gen_patch52.py`](../../../scw_tuning/scripts/gen_patch52.py).
> *(Fix rev 2: hardened `Cave_P52D_FrontAddLand` against the dual-caller Patch 18 Hook 22B crash in `CFrontAI::RemoveLandArmy`.)*

Resolves the open investigation recorded in
[`patch47_garrison_reserves_mission.md`](patch47_garrison_reserves_mission.md) Section 9.

---

## 1. Root Cause (Verified in `Darkest Hour_original.exe` v1.05.2 TENE)

Savegames serialize `mission = { ... }` and `movement = { ... }` accurately for both human and AI
countries, and `CMission::Read` (`0x00514620`) parses them intact. However, AI land and
naval-transport missions are wiped in two phases immediately on reload and on the first post-reload
AI update tick:

### Phase A — Immediate Wipe in `CMilitaryAI::Activate` (`0x0068FCA0`, before Hour 1)

On save load, packet `0x4D` invokes `CMilitaryAI::Activate` before the clock advances a single hour.
Throughout the unit-adoption loop over `pCountry->m_UnitList` (`+0x4508`), `CMilitaryAI::m_bActive`
(`byte [CMilitaryAI + 0x0E]`) is **`0`**:

1. **`CMilitaryAI::AddLandArmy` (`0x00697CA0`)**: at **`0x00697CCC`**, for every AI land army not
   under human military control (`FUN_006a8720 == 0`), unconditionally calls `CMission::StopMovement`
   (`0x0050BCA0`), which fires packet `0x86` (`mission = 0`) and packet `0x34` (cancels active
   movement), then assigns `pArmy->m_pAIController` (`+0x1F4`) = `CMilitaryAI*` (vtable `0x007F3D54`).
2. **`CInvasionAI::AddLandArmy` (`0x006A0FF0`)**: at **`0x006A1025`**, calls `0x0050BCA0` for any
   land army with a saved sea-transport target (`[pArmy + 0x298] > 0`).
3. **`CInvasionAI::AddNavy` (`0x006A1080`)**: at **`0x006A10A9`**, calls `0x0050BCA0` for every AI
   transport fleet (`GetTransportCapacity >= 1`).

*(Air units via `CAirMarshalAI::AddAirUnit` and combat fleets via `CAdmiralAI::AddNavy` do not call
`0x0050BCA0`, which is why air and combat naval missions survived reload in `autosave3.eug`.)*

### Phase B — Second Wipe on First `CMilitaryAI::Update` Adoption Tick

After `CMilitaryAI::Activate`, AI land armies hold `pArmy->m_pAIController == CMilitaryAI*`. On the
first AI update tick, `UpdateFronts` / `BalanceFrontsAndGarrisons` / `ManageExpeditionaryForces`
transfer armies into `CFrontAI` or `CGarrisonAI`:

4. **`CFrontAI::AddLandArmy` (`0x00689A90`)**: calls `0x0050BCA0` at `0x00689AB5` (already redirected
   by Patch 18 Hook 22B to `0x00DD3D92`, whose fallback tail at **`0x00DD3D9E`** jumps to `0x0050BCA0`).
5. **`CGarrisonAI::AddLandArmy` (`0x0068EE00`)**: calls `0x0050BCA0` at **`0x0068EE21`** and
   `pArmy->vtable[+0x74]()` (`CLandArmy::CancelMovement`) at **`0x0068EE2A`**.

Both phases must be guarded; fixing only Phase A preserves missions while paused at `t=0`, only for
Hour-1 adoption into `CFrontAI`/`CGarrisonAI` to wipe them on unpause.

---

## 2. Configuration (`db/mod_settings.ini`)

Added under `[AI]`:

```ini
; Persist AI Unit Missions Across Savegame Reload (Patch 52):
; Stops CMilitaryAI::Activate, CInvasionAI::AddLandArmy/AddNavy, and initial
; post-reload CFrontAI/CGarrisonAI adoption from cancelling saved AI land and
; naval-transport missions and movement paths on reload.
; 0 = Vanilla behavior (all AI land & transport missions cancelled on reload)
; 1 = Enabled (default; preserves saved AI unit missions and movement across reload)
PersistAIMissionsOnReload = 1
```

Setting `PersistAIMissionsOnReload = 0` restores exact retail cancellation behavior at all 5 sites.

---

## 3. Memory Map & Hook Architecture (`.mod` Section: `VA = FO + 0x00945000`)

All code and data sit in `VA 0x00DE8DC0..0x00DE8F04` (`FO 0x004A3DC0..0x004A3F04`, 324 bytes span;
252 zero bytes remain free up to `0x00DE9000`).

| Region | VA | File Offset | Size | Purpose |
|---|---|---|---|---|
| `Data_P52` | `0x00DE8DC0` | `0x004A3DC0` | 33 B | `u32 g_PersistAIMissionsOnReload` (default `1`) at `0x00DE8DC0`; `"AI\0"` at `0x00DE8DC4`; `"PersistAIMissionsOnReload\0"` at `0x00DE8DC7` |
| `Loader_P52_ReadConfig` | `0x00DE8DF0` | `0x004A3DF0` | 41 B | Chained from Patch 51 `Loader_P51` tail (`0x00DE8CEE`); calls `GetPrivateProfileIntA("AI", "PersistAIMissionsOnReload", 1, 0x00880830)` via `EBX`, normalizes non-zero to `1`, stores to `[0x00DE8DC0]`, jumps to `0x00DCB6F0` |
| `Cave_P52A_MilitaryAddLand` | `0x00DE8E20` | `0x004A3E20` | 23 B | Skips `0x0050BCA0` (`ret 4`) iff `g_PersistAIMissionsOnReload != 0 && byte [edi + 0x0E] == 0` |
| `Cave_P52B_InvasionAddLand` | `0x00DE8E40` | `0x004A3E40` | 30 B | Skips `0x0050BCA0` (`ret 4`) iff `g_PersistAIMissionsOnReload != 0 && (eax = [edi + 0x3C]) != 0 && byte [eax + 0x0E] == 0` |
| `Cave_P52C_InvasionAddNavy` | `0x00DE8E60` | `0x004A3E60` | 38 B | Skips `0x0050BCA0` (`ret 4`) iff `g_PersistAIMissionsOnReload != 0 && (eax = [esp + 0x18]) != 0 && (eax = [eax + 0x3C]) != 0 && byte [eax + 0x0E] == 0` |
| `Cave_P52D_FrontAddLand` | `0x00DE8E90` | `0x004A3E90` | 52 B | Skips `0x0050BCA0` (`ret 4`) iff `g_PersistAIMissionsOnReload != 0 && [esp] == 0x00689ABA` (`CFrontAI::AddLandArmy` caller only) `&& (eax = [esp + 4]) != 0 && (eax = [eax + 0x1F4]) != 0 && dword [eax] == 0x007F3D54` |
| `Cave_P52E_GarrisonAddLand` | `0x00DE8ED0` | `0x004A3ED0` | 52 B | Skips both `0x0050BCA0` and `vtable[+0x74]` (`add esp, 4; jmp 0x0068EE2D`) iff `g_PersistAIMissionsOnReload != 0 && (eax = [esi + 0x1F4]) != 0 && dword [eax] == 0x007F3D54`; otherwise executes original sequence and jumps to `0x0068EE2D` |

### Hook Sites

| Hook | VA | File Offset | Len | Original / Pre-Patch Bytes | Replacement |
|---|---|---|---|---|---|
| `Hook_P52_LoaderChain` | `0x00DE8CEE` | `0x004A3CEE` | 5 | `e9 fd 29 fe ff` | `jmp 0x00DE8DF0` |
| `Hook_P52A_MilitaryAddLand` | `0x00697CCC` | `0x00297CCC` | 5 | `e8 cf 3f e7 ff` | `call 0x00DE8E20` |
| `Hook_P52B_InvasionAddLand` | `0x006A1025` | `0x002A1025` | 5 | `e8 76 ac e6 ff` | `call 0x00DE8E40` |
| `Hook_P52C_InvasionAddNavy` | `0x006A10A9` | `0x002A10A9` | 5 | `e8 f2 ab e6 ff` | `call 0x00DE8E60` |
| `Hook_P52D_FrontAddLand` | `0x00DD3D9E` | `0x0048ED9E` | 7 | `b8 a0 bc 50 00 ff e0` | `jmp 0x00DE8E90; nop; nop` |
| `Hook_P52E_GarrisonAddLand` | `0x0068EE21` | `0x0028EE21` | 12 | `e8 7a ce e7 ff 8b 06 8b ce ff 50 74` | `jmp 0x00DE8ED0` + 7 `nop`s |

### Design Notes & Interactions

- **Why `pOld != 0 && [pOld] == 0x007F3D54` (not `NULL`)**: During reload, `CMilitaryAI::Activate`
  always sets `[pArmy + 0x1F4] = CMilitaryAI*` (`vtable 0x007F3D54`). Mid-game transfers via
  `RemoveUnit` (which clears `+0x1F4` to `NULL`) or direct `CFrontAI <-> CGarrisonAI` handoffs keep
  vanilla cancellation behavior.
- **Patch 18 Hook 22B (`0x00DD3D92`)**: Untouched. `g_bInMergeFront` is still checked before falling
  through to `0x00DD3D9E` -> `Cave_P52D_FrontAddLand`. Because Hook 22B is shared by both
  `CFrontAI::AddLandArmy` (`0x00689AB5`, return address `0x00689ABA`, `ESI = pArmy`) and
  `CFrontAI::RemoveLandArmy` (`0x00689B17`, return address `0x00689B1C`, `ESI = CFrontAI* + 0x12`),
  `Cave_P52D_FrontAddLand` explicitly checks `[esp] == 0x00689ABA` and loads `pArmy` from `[esp + 4]`
  (rev 2 fix for the `0x00DE8EA3` access violation encountered on save load with rev 1 `480264E7...`).
- **Patch 45 (`PersistUnitAIMembership`)**: Complementary. Patch 45 preserves which AI sub-controller
  owns each division across reload/SR; Patch 52 preserves the unit's mission and movement order
  itself.
- **Patch 47 (`EnableGarrisonReserveMission`)**: `CGarrisonAI::Update` rebuilds `CProvince + 0x492`
  before evaluating idle garrison armies, so preserved `reserves` and `anti_partisan_duty` missions
  remain intact without flicker while any mismatched mission is reassigned cleanly.
- **Patch 51 (`Loader_P51`)**: Untouched except its tail jump (`0x00DE8CEE`), chained to
  `Loader_P52_ReadConfig`. Patch 52 chunks run after Patch 18 and Patch 51 in `Apply-PatchToFile`.
- **Stack Frame Verification**: `CInvasionAI::AddNavy` (`0x006A1080..0x006A10A9`) executes
  `sub esp, 0x1c; push ebx/ebp/esi/edi; mov [esp+0x10], ecx; ...; push ebx; call 0x0050BCA0`, so
  `[esp + 0x18]` inside `Cave_P52C` holds `CInvasionAI*`, and `[CInvasionAI + 0x3C]` holds the parent
  `CMilitaryAI*` (set in `FUN_006A2880`).

---

## 4. Verification

- **Generator assertions (`scw_tuning/scripts/gen_patch52.py`)**: Passed all 6 pre-patch byte checks,
  `CInvasionAI::AddNavy` stack frame assertion, `CGarrisonAI::AddLandArmy` neighbor checks, `.mod`
  free-space zero check, and cave bounds checks.
- **Patcher verification (`tools/patch_darkest_hour.bat -Verify -Auto`)**:
  - `Darkest Hour_original.exe`: `Original (vanilla)` (`7A1AE8BB802377B6C9EC808F420ACE58475D1816464390422CF97AD450A51EB4`)
  - `Darkest Hour_modified.exe`: `Patched (all fixes)` (`7FE76199D5228FC03C03F5122DAC944EC2637F0260A3E1158930096F4341850D`)
  - `Darkest Hour.exe`: `Patched (all fixes)` (`7FE76199D5228FC03C03F5122DAC944EC2637F0260A3E1158930096F4341850D`)
- **Capstone post-patch disassembly**: Verified `Data_P52`, `Loader_P52_ReadConfig`, `Cave_P52A..E`,
  all 6 hook sites, intact neighbors (`0x00DD3D92..0x00DD3D9D`, `0x00DE8CE5..0x00DE8CED`), and 252
  trailing zero bytes (`0x00DE8F04..0x00DE9000`).
- **In-game verification**: Play-test verified (rev 2 fixes the `0x00DE8EA3` crash in
  `CFrontAI::RemoveLandArmy`, and AI missions persist cleanly across savegame reload).
