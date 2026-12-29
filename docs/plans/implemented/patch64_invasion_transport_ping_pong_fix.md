# Patch 64: `CInvasionAI` Transport Ping-Pong Deadlock Fix

**Status:** Implemented, Patched & Live-Verified (checksum `LQEI`).

## 1. Problem Overview & Root Cause

In `autosave2.eug` (`06:00 Nov 5, 1939`), Japan had 40 idle divisions ready at Nagoya (`1185`) for the Baoan (`1314`) invasion (initialized `1939-03-04` and stalled for 6+ months), yet Nagoya never assembled the required `(40 / 3) + 1 = 14` transports simultaneously (only `0–6` present, while 20 of Japan's 23 transport ships continuously crossed the Pacific in mid-ocean).

Root cause was a mutual fleet-theft ping-pong loop inside `CInvasionAI::Update`:

1. **Loop 1 (Invasion Staging Recall, `0x0069F3E6`):** Checked only whether any *moving* land army (`IsIdle() == 0`) was heading toward `fleet->loc`. It never protected an idle transport fleet sitting at a sea zone (`terrain == 8`) while an idle, movable, unembarked land army stood on that sea zone's coastal province (`port_seazone == fleet->loc`) waiting to board in Loop 3. So the moment a fleet arrived at `2215` (Maoka), `2200` (Wotje), or `2247` (Kolonia), Loop 1 immediately recalled it back to Nagoya (`1185`).
2. **Loop 2 (Peaceful Sea-Transport Dispatcher, `0x006A067E`):** Computed surplus transports at `fleet->loc` as `tp_present - peaceful_tp_needed` (`[esi + 4] - [esi + 8]`), completely ignoring active invasion staging demand at `fleet->loc`. The moment a fleet arrived back at Nagoya (`1185`), Loop 2 treated it as surplus and dispatched it straight back across the Pacific to `2215`/`2200`/`2247`.

As a result, 6 fleets (20 transports: `Dai 7/8/10/12/13/19 Kaigun`) bounced endlessly between Nagoya and the Pacific islands (`Dai 187 Gun` @ `7939`, `Dai 232 Gun` @ `1608`, `Dai 235/237 Gun` @ `1604`).

---

## 2. Solution & INI Configuration (`db/mod_settings.ini`)

Under `[AI]`:
```ini
; Prevent CInvasionAI staging-port recall and peaceful sea-transport loops from stealing each other's
; transport fleets in an infinite ping-pong deadlock (Patch 64):
; 0 = Vanilla behavior, 1 = Enabled (default)
FixTransportPingPong = 1
```

| Key | Type | Default | Description |
|---|---|---|---|
| `FixTransportPingPong` | bool `0/1` | `1` | `0` = vanilla behavior; `1` = protect sea-pickup fleets from Loop 1 recall and reserve staging-port transports from Loop 2 theft. |

---

## 3. Binary Implementation Details (`.mod` tail after Patch 63)

Generator script: [`scw_tuning/scripts/gen_patch64.py`](../../scw_tuning/scripts/gen_patch64.py)

### Memory Layout (no PE resize)

| Block | VA Range | File Offset | Size |
|---|---|---|---|
| `Data_P64` | `0x00DF8600..0x00DF8603` | `0x004B3600` | 4 bytes |
| `Str_P64` | `0x00DF8620..0x00DF8637` | `0x004B3620` | 24 bytes |
| `Code_P64` | `0x00DF8700..0x00DF8850` | `0x004B3700` | 337 bytes (112 insns, 1,967 B free remaining) |

### Hook Sites

| Hook | VA / File Offset | Len | Behavior |
|---|---|---|---|
| `Hook_P64_LoaderChain` | `0x00DF8119` / `0x004B3119` | 5B | Chains from `Loader_P63_ReadConfig` tail to `Loader_P64_ReadConfig`, then `jmp 0x00DCB6F0`. |
| `Hook_P64_Loop1ProtectSeaPickup` | `0x0069F3E6` / `0x0029F3E6` | 9B | When `esi->IsIdle() != 0`, protects idle sea fleet `edi` (`GetTransportCount() > 0`) from Loop 1 recall if `esi` is unembarked, non-retreating, out of combat, movable (`0x0051A4C0`), not at its target or own staging port, and its coastal province has `port_seazone == edi->loc`. |
| `Hook_P64_Loop2ProtectStaging` | `0x006A067E` / `0x002A067E` | 8B | Sums divisions in `CInvasionAI->m_Armies` (`[ebx + 0xB4]`) whose `staging_port == fleet->loc`, caps at Loop 1's demand formula `min(staging_divs, (total_tp * 4) / 5 + 1)`, and subtracts that reservation from Loop 2's surplus `edi`. |

---

## 4. Verification

- `python scw_tuning/scripts/gen_patch64.py --emit-bat`: 3/3 pristine hook bytes verified, 112 Capstone instructions decoded, 0 bad targets, `1,967` B free remaining.
- `patch_darkest_hour.bat` (both copies): `SHA256 = 171338673DB02DCBEF49A6A501D0D0DA63C8A710C6B8BAF6679F6922444E1A68`.
- Patched executables (`Darkest Hour.exe` and `Darkest Hour_modified.exe`): `SHA256 = 875EF6C1619C4E170C2FC4E84C9E697597E55FCA6F4AFCB75671D5F627EE50F3` (checksum `LQEI`).
- Capstone-verified all 3 hooks, jump table, `Loader_P64_ReadConfig`, `Data_P64`, and `Str_P64` directly in `Darkest Hour.exe`, plus live RAM `[0x00DF8600] == 1` and `[0x0069F3E6] == E9 1A 93 75 00 90 90 90 90`.
- **Live test (`autosave2.eug` -> `AutoSave_Argentina_1939_December_1.eug`, `autosave2.eug` left untouched):**
  - After 6+ months deadlocked, Japan launched the Baoan invasion **6 days** after load (`invasions.txt`: `1939-10-10 : Japan launching invasion with 38 (14) divisions from Nagoya`, i.e. Nov 11, 1939).
  - By **December 1, 1939**, `1314` (`Baoan`) was **captured and held by `JAP`** (10 Japanese divisions ashore: `Dai 7/35/36/45/61/62/72/129/133/136 Gun`).
  - `Dai 235 Gun` and `Dai 237 Gun` (`type = 9` garrisons) embarked from `1604` (Kolonia) and were delivered across the ocean to **`2529`**; `Dai 187 Gun` (`7939`) and `Dai 232 Gun` (`1608`) remain unembarked in their home islands with transport fleets en route.
