# Patch 63: Collective Attack ORG Withdrawal & Stationary Support Defense Min-ORG Enforcement

**Status:** Implemented (Patch 63).

## 1. Problem Overview & Root Cause

During analysis of Japan's stalled `1239` (Ningbo) ? `6498` (Yuyao) offensive across saves from Nov 1938 through `autosave2.eug` (`06:00 Feb 17, 1939`), two interacting engine/patch behaviors caused attacking spearheads to repeatedly reset march progress to `0` right before taking the province:

1. **Per-corps `0.20` ORG abort in `CFrontAI::ExecuteTactical` Loop 1 (`0x00685581`):**
   - Vanilla cancels an attacking corps individually as soon as its own `avg(cur_org / eff_max_org) < 0.20` (`[0x007E6868]`), discarding 100% of its accumulated march progress (`CLandArmy::CancelAttack` @ `0x0051BBD0`) even when the overall battle is winning and other attacking corps / `support_attack` units still have healthy ORG.
   - Combined with `0.1×` combat movement speed (`db/misc.txt`) and the `1239 ? 6498` march duration (7.6–12.3 days), this aborted `Dai 42 Gun` and `Dai 80 Gun` just 3 days short of capturing `6498`.
2. **Un-gated stationary `mission = 5` (`support_defense`) re-activation:**
   - Under Patch 49 (`SupportDefenseStayInPlace = 1`), `Cave_P49_OrderRetreatSingle/Whole` and `Cave_P49_PostBattleCancel` preserve `mission = 5` after combat ends or detaches.
   - `CMission::Update` case 5 (`0x0050CC98`) re-activated those units into every new battle without checking Patch 46's `SupportDefenseMinOrgRatio` (`0.25`), keeping 19 shattered `CHI` divisions in `5645` (`org = 1.1–1.7`) pinned on `support_defense target = 6498` for 38+ continuous days.

---

## 2. Solution & INI Configuration (`db/mod_settings.ini`)

Under `[FrontAI]`:
```ini
; --- Collective Attack ORG Withdrawal & SD Min-ORG Enforcement (Patch 63) ---
AttackWithdrawMinOrgRatio = 0.10
AttackWithdrawCollectiveOrg = 1
EnforceSupportDefenseMinOrg = 1
```

| Key | Type | Default | Description |
|---|---|---|---|
| `AttackWithdrawMinOrgRatio` | float `[0.0, 1.0]` | `0.10` | Minimum average ORG ratio (`cur_org / eff_max_org`) before `CFrontAI` Loop 1 cancels an attack (`0.20` = vanilla; `0.0` = disable AI ORG-based attack cancellation). |
| `AttackWithdrawCollectiveOrg` | bool `0/1` | `1` | `0` = vanilla per-corps check; `1` = collective division-weighted average across all attacking corps (`att_side` + pending adjacent friendly `mission = 4` `support_attack` units). |
| `EnforceSupportDefenseMinOrg` | bool `0/1` | `1` | `0` = legacy Patch 49 behavior; `1` = enforce Patch 46 `SupportDefenseMinOrgRatio` (`[0x00DDA154]`) on AI stationary `mission = 5` re-activation and off-province detach, clearing exhausted AI `mission = 5` orders so they can rest and reorg. |

---

## 3. Binary Implementation Details (`.mod` tail after Patch 62)

Generator script: [`scw_tuning/scripts/gen_patch63.py`](../../scw_tuning/scripts/gen_patch63.py)

### Memory Layout (no PE resize)

| Block | VA Range | File Offset | Size |
|---|---|---|---|
| `Data_P63` | `0x00DF7E00..0x00DF7E17` | `0x004B2E00` | 24 bytes |
| `Str_P63` | `0x00DF7E80..0x00DF7EDA` | `0x004B2E80` | 91 bytes |
| `Code_P63` | `0x00DF8000..0x00DF8488` | `0x004B3000` | 1,161 bytes (417 insns, 2,935 B free remaining) |

### Hook Sites

| Hook | VA / File Offset | Len | Behavior |
|---|---|---|---|
| `Hook_P63_LoaderChain` | `0x00DF75B4` / `0x004B25B4` | 5B | Chains from `Loader_P62` tail to `Loader_P63_ReadConfig`, then `jmp 0x00DCB6F0`. |
| `Hook_P63_Loop1PerCorpsOrg` | `0x00685581` / `0x00285581` | 6B | Replaces `fcomp [0x007E6868]`. If `AttackWithdrawCollectiveOrg != 0`, drops per-corps ratio and defers to Hook 3; otherwise compares against `AttackWithdrawMinOrgRatio`. |
| `Hook_P63_Loop1CollectiveOrg` | `0x0068568F` / `0x0028568F` | 8B | Computes division-weighted `avg(cur_org / eff_max_org)` across all units in `fp->attackers_list` (`[ebp+0x72]`) plus deduplicated pending adjacent friendly/allied `mission = 4` units targeting `target_prov`. Aborts all owned/mil-ctrl attackers via `0x006856D8` only if strictly `< AttackWithdrawMinOrgRatio`. Preserves `ebx == 0`. |
| `Hook_P63_SDCase5OrgGate` | `0x0050CC98` / `0x0010CC98` | 5B | Replaces `call 0x00512660` in `CMission::Update` case 5. For AI, non-human-mil-controlled `mission = 5` units below `SupportDefenseMinOrgRatio`, clears `mission = 5` via `0x0050BCA0` and skips re-activation. |
| `Hook_P63_DetachClearLowOrgSD` | `0x00DDF04F` / `0x0049A04F` | 5B | Replaces `call 0x005BACBB` in `fn_P49_DetachOffProvDefender` (shifted from `0x00DDF031` by Patch 49's 2026-12-28 `mission = 6` home-post guard). Cancels move first, then clears `mission = 5` (never `mission = 6` reserves) if AI, non-human-mil-controlled, and below `SupportDefenseMinOrgRatio`. |

---

## 4. Verification

- `python scw_tuning/scripts/gen_patch63.py --check`: all 5 hook pre-patch bytes verified, 417 Capstone instructions decoded, 0 bad branch targets.
- `patch_darkest_hour.bat` (both `tools/patch_darkest_hour.bat` and `..\..\patch_darkest_hour.bat`): `SHA256 = E4B2EBD4D492D7919C8FF704A46F6DDC0B404B48F26BA99C0591DF982B96373C` (previously `CB61285D6AB1D786CC0A63249EA1D1E5FBF1E66F483CD42123D92D1FAE2BCC44`).
- Patched executables (`Darkest Hour.exe` and `Darkest Hour_modified.exe`): `SHA256 = 0B9A42BB9A6C768050022E2EDCD7234747F4AB557B5B4BC2A65C70A98C4F29A1` (checksum `YMZD`, after Patch 49 2026-12-28 home-post guard shifted `Hook_P63_DetachClearLowOrgSD` from `0x00DDF031` to `0x00DDF04F`; previously `DA67E581E10FA06F5F868D70158840C55E984ABE1CE9EE39FB83C33971589515` / `DNZD`).
- Live test on `autosave2.eug` (`06:00 Feb 17, 1939` -> `AutoSave_Argentina_1939_March_1.eug`, `autosave2.eug` left untouched):
  - Launched patched `Darkest Hour.exe` (`DNZD`) cleanly under `x32dbg` and confirmed `Data_P63` @ `0x00DF7E00` loaded from `db/mod_settings.ini`: `AttackWithdrawMinOrgRatio = 0.10f` (`CD CC CC 3D`), `AttackWithdrawCollectiveOrg = 1`, `EnforceSupportDefenseMinOrg = 1`.
  - Loaded `autosave2.eug` as Argentina and ran cleanly past `March 1, 1939` with zero crashes or hangs.
  - **`6498` (`Yuyao`) captured by Japan on February 23, 1939 at 21:00** (6.5 days after load): by March 1, `JAP Dai 42 Gun` (`12d`, `str=100.0`, `org=38.1/58`) holds `6498` while `Dai 80 Gun` (`9d`, `str=100.0`, `org=34.5/58`, `hr=250`) marches in from `1239` to reinforce.
  - **Exhausted `support_defense` clearing verified:** in `5645` (`Linhai`), `CHI`'s previously pinned `mission = 5` corps (`Di'125 Jun` `9d` and `Di'22 Jun` `8d`) cleared their stale `support_defense` orders (`mis=[]`) and recovered ORG from `1.1–1.2` up to `23.3/70` and `25.8/73` (and strength from `30.8/22.2` up to `42.1/28.8`).
