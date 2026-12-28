# Patch 61 — Puppet/Military-Controlled Landmass Registration & Overseas Beachhead Stability

## Overview
Patch 61 resolves two related engine bugs causing amphibious AI nations (such as `JAP` invading Guangdong province `1317` between `autosave2.eug` and `autosave3.eug`) to immediately abandon and evacuate freshly captured beachheads:

1. **Isolated Puppet/Military-Controlled Beachhead Deadlock (`CLandmass::FloodFill`):**
   - When Event `2121` (`db/events/territoryExchange.txt`) transferred `1317` from `JAP` to puppet `U87` (`puppet = "JAP"`, `control = "JAP"`), `JAP` directly controlled `0` provinces in `1317`'s isolated 1-province `CLandmass`, so `pLandmass_1317` was dropped from `JAP->m_listLandmasses` (`+0xE880`).
   - `CMilitaryAI::UpdateFronts` (`0x00693EE0`) only scans `m_listLandmasses`, so it destroyed `JAP`'s `CFrontAI` on `1317` and refused to recreate it.
   - `ManageExpeditionaryForces` (`0x006939F0`) called `CLandmass::GetFrontLeader(JAP)` (`0x004CCB2C`), which skips military-controlled `U87` (`FUN_004a0d10 == 1`) and returns `JAP` itself — so `JAP` neither lent the troops to `U87` nor found a `CFrontAI` for `1317`, jumping directly to foreign repatriation (`0x00693CBD`) and shipping 8 of the 9 corps back to Tokyo (`1185`) while marching the 9th (`Dai 31 Gun`) overland toward Liaoning (`1394`).

2. **Direct-Control Beachhead Stripping & Cannibalization:**
   - `BalanceFrontsAndGarrisons` Loop A (`0x00696978`, over-strength release) and Loop B (`0x00696D88`, `min_garrison_prop` deficit release) stripped fresh 1-province beachheads down to `1` division (when `JAP` had `min_garrison_prop = 0.40` vs `30.5%` actual garrisons, a 9-div 1-prov beachhead scored `9/1 = 9.0` and was always Loop B's #1 strip target).
   - `CGarrisonAI::UpdateGarrisons` (`0x0068CB7D`) computed overseas `war_deficit = adj_enemy_divs * 2 - current_divs`, treating empty-neighbor beachheads as surplus and ignoring allied/puppet fronts.
   - `CMilitaryAI::PlanInvasions` (`0x00692A59`) had no guard against conscripting armies standing on small active overseas beachheads.

## Implementation (v2)
- Generator: [gen_patch61.py](../../../scw_tuning/scripts/gen_patch61.py) (`854` instructions, `2806 B` code, `20 B` data, `144 B` strings, `9` hooks, `0` misaligned targets)
- `.mod` layout (free zeroed space after Patch 60, no PE resize):
  - `Data_P61` @ `0x00DF6000` (`fo 0x004B1000`, 20 bytes)
  - `Str_P61` @ `0x00DF6100` (`fo 0x004B1100`, 144 bytes)
  - `Code_P61` @ `0x00DF6400..0x00DF6EF6` (`fo 0x004B1400`, 2806 bytes)
- Verified binary SHA256 (`Darkest Hour.exe` == `Darkest Hour_modified.exe`): `007A388B924063357CC97EEE54780006B6125855853CF0254554A115963AAF6D`
- Patcher SHA256 (`tools/patch_darkest_hour.bat` == game-root copy): `3441C8959970C14A002D896FA07122C5EAEB4F0FC20F6C60F5FBBB89ABE2FC00`

### `# China coast hack` (`map/Map_3/adj-defs.csv` lines 4469–4498)
`adj-defs.csv` keeps `Impassable` (`adj->type == 4`) links from `1237` (Shanghai) to 29 coastal Chinese provinces (`1314`, `1317`, `5646`, `1238`, `1217`, `1966`, `3775`, `2942`, etc.) for coastal supply and `JAP` front-leader retention over `U87`. Because vanilla `CProvinceGroup` flood-fill (`FUN_004ca879`) does **not** skip `adj->type == 4`:
- All coastal enclaves held with `1237` merged into the same `CProvinceGroup` (`0x3F500A00`) and mainland `CLandmass` (`0x2EC8BA28`).
- After Patch 60 blocked SR across impassable/enemy territory, `CGarrisonAI` still saw matching `m_pLandmass` pointers and dispatched overland marches straight through enemy China (`1314 -> 5646/3775`, `1238 -> 1314`) instead of rejecting intra-area walks or falling through to sea transport (`0x0068DF9C`).
- `CountLandmassProvs` returned `> 6` and skipped Patch 61 beachhead protection and reinforcement.

Patch 61 v2 leaves `adj-defs.csv` untouched and fixes all three issues at runtime.

### Hooks
| Hook | VA | Bytes | Signature | Effect |
|---|---:|---:|:---:|---|
| `Hook_P61_LoaderChain` | `0x00DF4A2F` | 5 | — | Chains off Patch 60 loader tail into `Loader_P61_ReadConfig` ? `0x00DCB6F0` |
| `Hook_P61_FloodFillAddMaster` | `0x004CC924` | 6 | `SIG61` | After `pCtrl->AddLandmass(pLandmass)`, also registers the landmass for `pCtrl`'s puppet master (`+0x12DA -> +0x3B30`) and any military-controlling country (`+0x34AC+tag != 0`) |
| `Hook_P61_LoopABeachhead` | `0x00696978` | 7 | — | Stops `BalanceFrontsAndGarrisons` Loop A from releasing units on a small overseas beachhead at or below `BeachheadMinDivisions` |
| `Hook_P61_LoopBBeachhead` | `0x00696D88` | 7 | — | Skips small overseas beachheads at or below `BeachheadMinDivisions` during `min_garrison_prop` Loop B release |
| `Hook_P61_GarrisonReinforce` | `0x0068CB7D` | 6 | — | Raises `CGarrisonAI` wartime demand target on an isolated small overseas area hosting our active beachhead front(s) to `max(sum_front_enemy_divs * 2, BeachheadMinReinforceDivisions)` |
| `Hook_P61_PlanInvasionsGuard` | `0x00692A59` | 7 | — | Blocks `PlanInvasions` from conscripting armies sitting on a passable-only small overseas beachhead component hosting an active `CFrontAI` |
| `Hook_P61_GarrisonIntraLandPath` | `0x0068CFCB` | 7 | — | Runs `CStratRedeployPathFinder` (`0x007E8C28`) + A\* (`0x00431220`) before intra-area garrison walking; skips unit if no passable friendly land path exists |
| `Hook_P61_GarrisonInterLandPath` | `0x0068DD5C` | 7 | — | Runs `CStratRedeployPathFinder` (`0x007E8C28`) + A\* (`0x00431220`) before inter-area overland reinforcement; returns `al = 0` to `0x0068DE20` so `CGarrisonAI` falls through to sea shipping (`0x0068DF9C`) |
| `Hook_P61_BeachheadSeaReinforce` | `0x0068D922` | 6 | — | Walks `pMilAI->m_Fronts` directly before the normal inter-area loop and ships mobile surplus garrison armies from `local_70` (`[ebp-0x70]`) via `CMilitaryAI::ShipArmyToProvince` (`0x00696EF0`) to any passable-only small overseas beachhead port (including puppet-controlled `U87` beachheads or coastal enclaves merged by `adj-defs.csv`) below `max(m_nEnemyDivs * 2, BeachheadMinReinforceDivisions)` |

### Small Overseas Beachhead Definition (Passable-Only BFS)
A front/area qualifies as a small overseas beachhead only when **all** hold (`fn_P61_CollectSmallBeachhead`):
- Starting from the front/area seed province, BFS only follows **passable** (`adj->type != 4`) edges into provinces whose controller passes `CCountry::CanEnterOrTraceSupply` (`0x0044A690`)
- Never reaches the country's capital province (`0x004A0750`) (never affects home landmass, e.g. Germany invading Norway in 1940 while fighting France)
- Total passable friendly component size is in `[1, BeachheadMaxProvinces]` (never affects large overseas theaters such as Manchuria/North China or continental Europe)
- For `Loop A` / `Loop B` / `GarrisonReinforce` / `BeachheadSeaReinforce`, `1 <= front_provs <= BeachheadMaxProvinces` (and `BeachheadSeaReinforce` additionally requires a coastal port province, preferring naval bases)

### `[AI]` INI Keys (`db/mod_settings.ini`)
| Key | Default | Description |
|---|---:|---|
| `RegisterPuppetLandmasses` | `1` | Register puppet/military-controlled landmasses into master/controller's `m_listLandmasses` |
| `BeachheadMaxProvinces` | `6` | Max friendly provinces in an overseas landmass to qualify as a small beachhead (`0` disables, clamped `0..50`) |
| `BeachheadMinDivisions` | `8` | Min front divisions protected from Loop A / Loop B release on a small overseas beachhead (`0` disables, clamped `0..50`) |
| `BeachheadMinReinforceDivisions` | `8` | Min `CGarrisonAI` wartime reinforcement demand target for a small overseas beachhead (`0` disables, clamped `0..50`) |
| `ProtectBeachheadFromInvasionConscription` | `1` | Block `PlanInvasions` from poaching divisions off a small overseas beachhead |
